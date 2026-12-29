"""Bound Docker to the local daemon and disposable, resource-limited containers."""

import os
import re
import shutil
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import monotonic
from uuid import uuid4

from contractguard.process import ProcessResult, clean_text, run_process
from contractguard.registry import REPO_ROOT, hash_bytes
from contractguard.verification.isolation import CPUS, MEMORY_BYTES, PIDS, TMPFS_BYTES, UID

IMAGE_TAG = "contractguard-runner:m2"
STAGE_TIMEOUT = 15
RUN_TIMEOUT = 120
CLEANUP_TIMEOUT = 8
LABEL = "org.contractguard.m2"
IMAGE_QUERY = (
    '{{.Id}} {{index .Config.Labels "org.contractguard.lock-sha256"}} '
    '{{index .Config.Labels "org.contractguard.recipe-sha256"}}'
)


class RunnerError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def local_socket() -> Path:
    configured = os.environ.get("CONTRACTGUARD_DOCKER_SOCKET")
    desktop = Path.home() / ".docker/run/docker.sock"
    candidates = [Path(configured)] if configured else [desktop, Path("/var/run/docker.sock")]
    for path in candidates:
        try:
            if path.is_absolute() and stat.S_ISSOCK(path.stat().st_mode):
                return path
        except OSError:
            continue
    raise RunnerError("docker_unavailable", "A local Docker Unix socket is required")


class Sandbox:
    def __init__(
        self,
        workspace: Path,
        *,
        stage_timeout: float = STAGE_TIMEOUT,
        run_timeout: float = RUN_TIMEOUT,
    ) -> None:
        if not (0 < stage_timeout <= STAGE_TIMEOUT and 0 < run_timeout <= RUN_TIMEOUT):
            raise RunnerError(
                "invalid_runner_limits", "Requested time limits exceed M2 runner bounds"
            )
        docker = shutil.which("docker")
        if docker is None:
            raise RunnerError("docker_unavailable", "The Docker CLI is required")
        self.workspace = workspace
        self.stage_timeout = stage_timeout
        self.run_timeout = run_timeout
        self.deadline = monotonic() + run_timeout
        self.label = uuid4().hex
        config = workspace / "docker-config"
        config.mkdir()
        self.command = [
            str(Path(docker).absolute()),
            "--config",
            str(config),
            "--host",
            f"unix://{local_socket()}",
        ]
        result = self.checked(
            ["image", "inspect", "--format", IMAGE_QUERY, IMAGE_TAG], "runner_image"
        )
        image, *labels = result.stdout.decode().split() or [""]
        expected = [
            hash_bytes((REPO_ROOT / path).read_bytes())
            for path in ("uv.lock", "infra/m2/Dockerfile")
        ]
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image) or labels != expected:
            raise RunnerError(
                "runner_image_stale", "Rebuild the pinned runner with make runner-image"
            )
        self.image = image

    def limits(self) -> dict[str, int | float]:
        return {
            "cpu": CPUS,
            "memory_bytes": MEMORY_BYTES,
            "pids": PIDS,
            "tmpfs_bytes": TMPFS_BYTES,
            "stage_seconds": self.stage_timeout,
            "run_seconds": self.run_timeout,
            "cleanup_seconds": CLEANUP_TIMEOUT,
        }

    def invoke(self, args: list[str], *, cleanup: bool = False) -> ProcessResult:
        timeout = (
            CLEANUP_TIMEOUT if cleanup else min(self.stage_timeout, self.deadline - monotonic())
        )
        if timeout <= 0:
            return ProcessResult(None, b"", b"", 0, "timeout")
        return run_process([*self.command, *args], self.workspace, timeout)

    def checked(self, args: list[str], stage: str) -> ProcessResult:
        result = self.invoke(args)
        if result.error or result.exit_code != 0:
            suffix = result.error or "failed"
            detail = clean_text(
                result.stderr.decode(errors="replace").strip(), self.workspace, 1000
            )
            message = f"Docker {stage.replace('_', ' ')} failed ({suffix})"
            raise RunnerError(f"{stage}_{suffix}", f"{message}. {detail}" if detail else message)
        return result

    def remove(self, args: list[str]) -> None:
        result = self.invoke(args, cleanup=True)
        name = args[-1]
        absent = {
            f"Error response from daemon: No such container: {name}".encode(),
            f"Error response from daemon: get {name}: no such volume".encode(),
        }
        if result.error or (result.exit_code != 0 and result.stderr.strip() not in absent):
            raise RunnerError("runner_cleanup_failed", "Docker could not confirm resource cleanup")

    @contextmanager
    def channel(self) -> Iterator[str]:
        name = f"cg-channel-{uuid4().hex}"
        try:
            self.checked(
                ["volume", "create", "--label", f"{LABEL}={self.label}", name], "volume_create"
            )
            yield name
        finally:
            self.remove(["volume", "rm", name])

    @contextmanager
    def container(
        self,
        payload: Path,
        channel: str,
        arguments: list[str],
        *,
        service: bool = False,
    ) -> Iterator[str]:
        name = f"cg-run-{uuid4().hex}"
        channel_mount = f"type=volume,source={channel},target=/channel"
        if not service:
            channel_mount += ",readonly"
        try:
            self.checked(
                [
                    "create",
                    "--name",
                    name,
                    "--label",
                    f"{LABEL}={self.label}",
                    "--pull=never",
                    "--network=none",
                    "--ipc=private",
                    "--cgroupns=private",
                    "--read-only",
                    "--cap-drop=ALL",
                    "--security-opt=no-new-privileges",
                    "--user",
                    f"{UID}:{UID}",
                    "--init",
                    "--log-driver=none",
                    "--cpus",
                    str(CPUS),
                    "--memory",
                    str(MEMORY_BYTES),
                    "--memory-swap",
                    str(MEMORY_BYTES),
                    "--pids-limit",
                    str(PIDS),
                    "--ulimit",
                    f"fsize={TMPFS_BYTES}:{TMPFS_BYTES}",
                    "--tmpfs",
                    f"/tmp:rw,noexec,nosuid,nodev,size={TMPFS_BYTES},mode=1777",
                    "--mount",
                    f"type=bind,source={payload},target=/payload,readonly",
                    "--mount",
                    channel_mount,
                    "--workdir",
                    "/payload",
                    "--env",
                    "PYTHONDONTWRITEBYTECODE=1",
                    "--env",
                    "PYTHONHASHSEED=0",
                    "--env",
                    "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
                    "--entrypoint",
                    "/usr/local/bin/python",
                    self.image,
                    "-B",
                    *arguments,
                ],
                "container_create",
            )
            yield name
        finally:
            self.remove(["container", "rm", "--force", name])

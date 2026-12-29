"""Boundary for oasdiff 1.46.0 and its versioned JSON protocol."""

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Literal, Protocol

from pydantic import Field, TypeAdapter, ValidationError

from contractguard.contracts.specs import Spec
from contractguard.errors import AnalysisError
from contractguard.models import EvidenceModel, Issue
from contractguard.process import ProcessResult, clean_text, run_process

OASDIFF_VERSION = "1.46.0"
COMMON_FLAGS = ["--config", "config.yaml", "--allow-external-refs=false", "--format", "json"]


class Finding(EvidenceModel):
    # The pinned CLI additionally provides origins/fingerprints. They are source-dependent.
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    level: Literal[1, 2, 3]
    operation: str = ""
    path: str = ""
    operationId: str = ""
    section: str = ""


FINDINGS = TypeAdapter(list[Finding])


@dataclass(frozen=True)
class DiffEvidence:
    engine: str
    version: str
    findings: list[Finding]
    warnings: list[Issue]
    duration_seconds: float


class DiffAdapter(Protocol):
    def compare(self, old: Spec, new: Spec) -> DiffEvidence: ...


def parse_findings(
    result: ProcessResult, stage: str, fail_level: int, workspace: Path
) -> list[Finding]:
    if result.error:
        raise AnalysisError(
            "infra_error", f"diff_{result.error}", f"oasdiff {stage}: {result.error}"
        )
    if result.exit_code == 102 and stage.startswith("validate"):
        raise AnalysisError("invalid_input", "invalid_spec", f"oasdiff could not load {stage[9:]}")
    if result.exit_code not in (0, 1):
        raise AnalysisError(
            "infra_error", "diff_exit_error", f"oasdiff {stage} exited {result.exit_code}"
        )
    try:
        findings = FINDINGS.validate_json(result.stdout, extra="ignore")
    except ValidationError as exc:
        raise AnalysisError(
            "infra_error", "diff_invalid_output", f"Invalid oasdiff {stage} JSON"
        ) from exc
    if (result.exit_code == 1) != any(finding.level >= fail_level for finding in findings):
        raise AnalysisError(
            "infra_error",
            "diff_inconsistent_exit",
            f"oasdiff {stage} exit contradicts its findings",
        )
    if result.stderr.strip():
        stderr = clean_text(result.stderr.decode(errors="replace"), workspace, 500)
        raise AnalysisError(
            "infra_error",
            "diff_unexpected_stderr",
            f"oasdiff {stage}: {stderr}",
        )
    if stage == "breaking" and any(item.level < 2 for item in findings):
        raise AnalysisError("infra_error", "diff_invalid_output", "Unexpected non-breaking finding")
    return findings


class Oasdiff:
    def __init__(self, executable: str | None = None, timeout: float = 10) -> None:
        self.executable = executable
        self.timeout = timeout

    def compare(self, old: Spec, new: Spec) -> DiffEvidence:
        started = monotonic()
        executable = shutil.which(self.executable or os.environ.get("OASDIFF", "oasdiff"))
        if executable is None:
            raise AnalysisError("infra_error", "diff_tool_missing", "Install oasdiff 1.46.0")
        binary = str(Path(executable).absolute())
        try:
            with TemporaryDirectory(prefix="contractguard-diff-") as directory:
                return self._compare(binary, Path(directory).resolve(), old, new, started)
        except OSError as exc:
            raise AnalysisError(
                "infra_error", "diff_workspace_error", "Cannot stage OpenAPI inputs"
            ) from exc

    def _compare(
        self, binary: str, workspace: Path, old: Spec, new: Spec, started: float
    ) -> DiffEvidence:
        environment = {"TMPDIR": str(workspace), "XDG_CONFIG_HOME": str(workspace)}
        version = run_process([binary, "--version"], workspace, self.timeout, environment)
        if version.error:
            raise AnalysisError(
                "infra_error", f"diff_{version.error}", f"oasdiff version probe: {version.error}"
            )
        if version.exit_code != 0 or version.stderr.strip():
            raise AnalysisError(
                "infra_error", "diff_version_probe_failed", "Cannot run oasdiff --version"
            )
        if version.stdout.strip() != f"oasdiff version {OASDIFF_VERSION}".encode():
            raise AnalysisError(
                "infra_error", "diff_version_mismatch", f"oasdiff {OASDIFF_VERSION} is required"
            )

        (workspace / "config.yaml").write_text("{}\n", encoding="utf-8")
        (workspace / "old.json").write_bytes(old.contents)
        (workspace / "new.json").write_bytes(new.contents)
        warnings = []
        for label in ("old", "new"):
            findings = parse_findings(
                run_process(
                    [binary, "validate", *COMMON_FLAGS, "--fail-on", "ERR", f"{label}.json"],
                    workspace,
                    self.timeout,
                    environment,
                ),
                f"validate {label}",
                3,
                workspace,
            )
            for finding in findings:
                message = f"{label} spec: {finding.id}: {clean_text(finding.text, workspace, 500)}"
                if finding.level == 3:
                    raise AnalysisError("invalid_input", "invalid_spec", message)
                warnings.append(Issue(code="spec_validation_warning", message=message))

        findings = parse_findings(
            run_process(
                [
                    binary,
                    "breaking",
                    *COMMON_FLAGS,
                    "--fail-on",
                    "WARN",
                    "--fetch=false",
                    "--open=false",
                    "old.json",
                    "new.json",
                ],
                workspace,
                self.timeout,
                environment,
            ),
            "breaking",
            2,
            workspace,
        )
        return DiffEvidence("oasdiff", OASDIFF_VERSION, findings, warnings, monotonic() - started)

"""Bounded subprocess capture for the pinned diff tool and trusted Pytest runs."""

import os
import selectors
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Literal

MAX_OUTPUT_BYTES = 512 * 1024


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    duration_seconds: float
    error: Literal["launch_failed", "timeout", "output_limit", "capture_failed"] | None = None


def run_process(
    command: list[str],
    cwd: Path,
    timeout: float,
    env: dict[str, str] | None = None,
    *,
    input_bytes: bytes | None = None,
) -> ProcessResult:
    started = monotonic()
    blocks: list[bytearray] = [bytearray(), bytearray()]
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env={"PATH": os.defpath, **(env or {})},
            stdin=subprocess.DEVNULL if input_bytes is None else subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError:
        return ProcessResult(None, b"", b"", monotonic() - started, "launch_failed")

    error: Literal["timeout", "output_limit", "capture_failed"] | None = None
    interrupted = False
    assert process.stdout is not None and process.stderr is not None
    with process, selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ, 0)
        selector.register(process.stderr, selectors.EVENT_READ, 1)
        pending = memoryview(input_bytes or b"")
        input_stream = process.stdin
        if input_stream is not None:
            if pending:
                os.set_blocking(input_stream.fileno(), False)
                selector.register(input_stream, selectors.EVENT_WRITE)
            else:
                input_stream.close()
        try:
            while selector.get_map():
                remaining = started + timeout - monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                for key, event in selector.select(remaining):
                    if event == selectors.EVENT_WRITE:
                        try:
                            pending = pending[os.write(key.fd, pending) :]
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            pending = pending[len(pending) :]
                        if not pending and input_stream is not None:
                            selector.unregister(key.fileobj)
                            input_stream.close()
                        continue
                    chunk = os.read(key.fd, 8192)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    stream = blocks[key.data]
                    free = MAX_OUTPUT_BYTES - len(stream)
                    stream.extend(chunk[:free])
                    if len(chunk) > free:
                        error = "output_limit"
                        break
                if error:
                    break
            if error is None:
                process.wait(timeout=max(0, started + timeout - monotonic()))
        except subprocess.TimeoutExpired:
            error = "timeout"
        except OSError:
            error = "capture_failed"
        except BaseException:
            interrupted = True
            raise
        finally:
            if error or interrupted:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
    return ProcessResult(
        process.returncode, bytes(blocks[0]), bytes(blocks[1]), monotonic() - started, error
    )


def clean_text(text: str, workspace: Path, limit: int = 16_384) -> str:
    text = text.replace(str(workspace), "<workspace>")
    text = "".join(char for char in text if char.isprintable() or char in "\n\t")
    return text if len(text) <= limit else text[:limit] + "\n[truncated]"

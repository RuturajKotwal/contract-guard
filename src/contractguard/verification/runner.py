"""Stage pinned files and capture isolated suite and service evidence."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from pydantic import JsonValue

from contractguard.execution import classify_session
from contractguard.models import EvidenceModel, ExecutionEvidence, Issue
from contractguard.process import ProcessResult, clean_text
from contractguard.pytest_worker import SessionEvidence
from contractguard.registry import Fixture, hash_bytes, json_bytes
from contractguard.verification.container_suite import EVIDENCE_PREFIX
from contractguard.verification.models import Backend
from contractguard.verification.policy import PATCH_PATH
from contractguard.verification.sandbox import RunnerError, Sandbox

PACKAGE = Path(__file__).resolve().parents[1]
COMMON = (
    "__init__.py",
    "verification/__init__.py",
    "verification/isolation.py",
    "verification/container_client.py",
)
SERVICE_FILES = ("__init__.py", "service.py", "regressions.py")
SUITE_FILES = ("tests/test_health.py", PATCH_PATH)


class ServiceObservation(EvidenceModel):
    health_status: int
    health_body: JsonValue
    status: int
    body: JsonValue
    spec_status: int
    spec: JsonValue


@dataclass(frozen=True)
class Payloads:
    service: Path
    suite: Path
    sha256: str


def stage_payloads(root: Path, fixture: Fixture, repaired: bytes) -> Payloads:
    service = {f"{fixture.location}/{name}": fixture.files[name] for name in SERVICE_FILES}
    service["fixtures/__init__.py"] = b""
    suite = {name: fixture.files[name] for name in SUITE_FILES}
    suite[PATCH_PATH] = repaired
    suite["pytest.ini"] = b"[pytest]\n"
    for payload, scripts in (
        (service, (*COMMON, "verification/container_service.py")),
        (
            suite,
            (
                *COMMON,
                "models.py",
                "process.py",
                "pytest_worker.py",
                "verification/container_suite.py",
            ),
        ),
    ):
        for file in scripts:
            payload[f"contractguard/{file}"] = (PACKAGE / file).read_bytes()

    fingerprints = {}
    for kind, entries in (("service", service), ("suite", suite)):
        for path, content in entries.items():
            destination = root / kind / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
            fingerprints[f"{kind}/{path}"] = hash_bytes(content)
    return Payloads(root / "service", root / "suite", hash_bytes(json_bytes(fingerprints)))


def parse_execution(
    result: ProcessResult, variant: str, expected: list[str], workspace: Path
) -> ExecutionEvidence:
    lines = result.stdout.decode(errors="replace").splitlines()
    evidence_lines = [
        line.removeprefix(EVIDENCE_PREFIX) for line in lines if line.startswith(EVIDENCE_PREFIX)
    ]
    execution = ExecutionEvidence(
        variant=variant,
        status="infra_error",
        exit_code=result.exit_code,
        duration_seconds=result.duration_seconds,
        stdout=clean_text(
            "\n".join(line for line in lines if not line.startswith(EVIDENCE_PREFIX)), workspace
        ),
        stderr=clean_text(result.stderr.decode(errors="replace"), workspace),
    )
    if result.error is not None:
        execution.issue = Issue(
            code=f"runner_{result.error}", message=f"Isolated suite {result.error}"
        )
        return execution
    if len(evidence_lines) != 1:
        execution.issue = Issue(
            code="missing_suite_evidence", message="Expected one Pytest session record"
        )
        return execution
    try:
        session = SessionEvidence.model_validate_json(evidence_lines[0])
    except ValueError:
        execution.issue = Issue(
            code="invalid_suite_evidence", message="Could not validate Pytest session record"
        )
        return execution
    execution.tests, execution.counts, execution.issue = classify_session(
        session,
        result.exit_code,
        expected,
    )
    execution.collection_errors = session.collection_errors
    if execution.issue is None:
        if execution.counts.skipped:
            execution.status = "incomplete"
            execution.issue = Issue(
                code="runner_skipped_test", message="Required tests were skipped or xfailed"
            )
        elif execution.counts.failed:
            execution.status = "failed"
        else:
            execution.status = "passed"
    return execution


@dataclass(frozen=True)
class BackendSession:
    sandbox: Sandbox
    variant: Backend
    channel: str
    suite: Path
    observation: ServiceObservation

    def execute(self, expected: list[str], *, target: str | None = None) -> ExecutionEvidence:
        args = ["-m", "contractguard.verification.container_suite", target or "tests"]
        with self.sandbox.container(self.suite, self.channel, args) as name:
            result = self.sandbox.invoke(["container", "start", "--attach", name])
        return parse_execution(result, self.variant, expected, self.sandbox.workspace)


@contextmanager
def open_backend(
    sandbox: Sandbox, payloads: Payloads, variant: Backend
) -> Iterator[BackendSession]:
    with sandbox.channel() as channel:
        args = ["-m", "contractguard.verification.container_service", variant]
        with sandbox.container(payloads.service, channel, args, service=True) as name:
            sandbox.checked(["container", "start", name], "service_start")
            result = sandbox.checked(
                [
                    "exec",
                    name,
                    "python",
                    "-B",
                    "-m",
                    "contractguard.verification.container_service",
                    "probe",
                ],
                "service_probe",
            )
            try:
                observation = ServiceObservation.model_validate_json(result.stdout)
            except ValueError as exc:
                raise RunnerError(
                    "invalid_service_evidence", "Could not validate service observations"
                ) from exc
            yield BackendSession(sandbox, variant, channel, payloads.suite, observation)

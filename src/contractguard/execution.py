"""Run unchanged, registered consumer tests in a per-invocation workspace."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Literal

from contractguard.models import ExecutionEvidence, Issue, TestCounts, TestObservation, TestPhase
from contractguard.process import clean_text, run_process
from contractguard.pytest_worker import SessionEvidence
from contractguard.registry import Fixture, Variant

MAX_RESULT_BYTES = 1024 * 1024


def test_status(phases: list[TestPhase]) -> Literal["passed", "failed", "skipped", "error"]:
    names = [phase.phase for phase in phases]
    if names not in (["setup", "call", "teardown"], ["setup", "teardown"]):
        return "error"
    if any(phase.outcome == "failed" and phase.phase != "call" for phase in phases):
        return "error"
    if any(phase.expected_failure or phase.outcome == "skipped" for phase in phases):
        return "skipped"
    if len(phases) != 3:
        return "error"
    if phases[1].outcome == "failed":
        return "failed"
    return "passed"


def classify_session(
    session: SessionEvidence, exit_code: int | None, expected: list[str]
) -> tuple[list[TestObservation], TestCounts, Issue | None]:
    tests = [
        TestObservation(node_id=node, status=test_status(phases), phases=phases)
        for node, phases in sorted(session.phases.items())
    ]
    counts = TestCounts(
        collected=len(session.collected),
        passed=sum(test.status == "passed" for test in tests),
        failed=sum(test.status == "failed" for test in tests),
        skipped=sum(test.status == "skipped" for test in tests),
        errors=sum(test.status == "error" for test in tests) + len(session.collection_errors),
    )
    if session.collection_errors or exit_code not in (0, 1):
        issue = Issue(
            code="pytest_execution_error", message="Pytest did not complete a normal test session"
        )
    elif session.exit_code != exit_code or sorted(session.phases) != sorted(session.collected):
        issue = Issue(
            code="pytest_inconsistent_evidence", message="Pytest session evidence is inconsistent"
        )
    elif counts.errors:
        issue = Issue(code="pytest_phase_error", message="A test setup, teardown or report failed")
    elif sorted(expected) != sorted(session.collected):
        issue = Issue(
            code="pytest_inventory_mismatch", message="Collected test IDs differ from the manifest"
        )
    elif (exit_code == 1) != (counts.failed > 0):
        issue = Issue(
            code="pytest_inconsistent_exit", message="Pytest exit disagrees with test outcomes"
        )
    else:
        issue = None
    return tests, counts, issue


def run_tests(fixture: Fixture, variant: Variant, timeout: float = 30) -> ExecutionEvidence:
    started = monotonic()
    try:
        with TemporaryDirectory(prefix="contractguard-tests-") as directory:
            return _run_tests(fixture, variant, Path(directory).resolve(), timeout)
    except OSError:
        return ExecutionEvidence(
            variant=variant,
            status="infra_error",
            exit_code=None,
            duration_seconds=monotonic() - started,
            issue=Issue(
                code="pytest_workspace_error", message="Cannot create or clean up test workspace"
            ),
        )


def _run_tests(fixture: Fixture, variant: Variant, root: Path, timeout: float) -> ExecutionEvidence:
    workspace = root / fixture.location
    for name in fixture.manifest.execution_files:
        destination = workspace / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(fixture.files[name])
    (root / "fixtures" / "__init__.py").touch()
    (workspace / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    src = Path(__file__).resolve().parents[1]
    result = run_process(
        [sys.executable, "-m", "contractguard.pytest_worker"],
        workspace,
        timeout,
        {
            "PYTHONPATH": os.pathsep.join((str(src), str(root))),
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
            "PYTHONIOENCODING": "utf-8",
            "TMPDIR": str(root),
            "CONTRACTGUARD_FIXTURE_VARIANT": variant,
        },
    )
    execution = ExecutionEvidence(
        variant=variant,
        status="infra_error",
        exit_code=result.exit_code,
        duration_seconds=result.duration_seconds,
        stdout=clean_text(result.stdout.decode(errors="replace"), root),
        stderr=clean_text(result.stderr.decode(errors="replace"), root),
    )
    if result.error:
        execution.issue = Issue(code=f"pytest_{result.error}", message=f"Pytest {result.error}")
        return execution

    try:
        with (workspace / "results.json").open("rb") as stream:
            raw = stream.read(MAX_RESULT_BYTES + 1)
        if len(raw) > MAX_RESULT_BYTES:
            raise ValueError("Too many result bytes")
        session = SessionEvidence.model_validate_json(raw)
    except (OSError, ValueError):
        execution.issue = Issue(
            code="pytest_missing_evidence", message="No valid Pytest session evidence"
        )
        return execution

    execution.tests, execution.counts, execution.issue = classify_session(
        session,
        result.exit_code,
        fixture.manifest.expected_node_ids,
    )
    execution.collection_errors = session.collection_errors
    if execution.issue is None:
        if execution.counts.skipped:
            execution.status = "incomplete"
            execution.issue = Issue(
                code="pytest_skipped_tests", message="Required tests were skipped or xfailed"
            )
        elif execution.counts.failed:
            execution.status = "failed"
        else:
            execution.status = "passed"
    return execution

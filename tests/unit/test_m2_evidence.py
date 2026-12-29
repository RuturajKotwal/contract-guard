from datetime import UTC, datetime
from pathlib import Path

import pytest

from contractguard.models import Issue
from contractguard.process import ProcessResult
from contractguard.verification.models import Check, VerificationReport
from contractguard.verification.oracle import is_expected_kill
from contractguard.verification.policy import TARGET
from contractguard.verification.runner import parse_execution
from contractguard.verification.verify import GATES, finish_execution, record


@pytest.mark.parametrize(
    ("stdout", "code"),
    [
        (b"", "missing_suite_evidence"),
        (b"CONTRACTGUARD_SESSION {oops}\n", "invalid_suite_evidence"),
    ],
)
def test_missing_or_malformed_session_is_infrastructure_error(
    tmp_path: Path,
    stdout: bytes,
    code: str,
) -> None:
    result = parse_execution(ProcessResult(0, stdout, b"", 0.1), "v2", [TARGET], tmp_path)
    assert result.status == "infra_error"
    assert result.issue and result.issue.code == code
    assert not is_expected_kill(result, TARGET, "expected two transactions")


def test_exit_one_without_candidate_assertion_cannot_kill_mutant(tmp_path: Path) -> None:
    result = parse_execution(ProcessResult(1, b"", b"", 0.1), "wrong_id", [TARGET], tmp_path)
    assert result.exit_code == 1
    assert not is_expected_kill(result, TARGET, "unexpected transaction identities")


def test_timeout_cannot_count_as_pass_or_mutant_kill(tmp_path: Path) -> None:
    result = parse_execution(
        ProcessResult(-9, b"", b"", 0.1, "timeout"), "wrong_id", [TARGET], tmp_path
    )
    assert result.status == "infra_error"
    assert result.issue and result.issue.code == "runner_timeout"
    assert not is_expected_kill(result, TARGET, "unexpected transaction identities")


def test_incomplete_report_cannot_verify() -> None:
    report = VerificationReport(
        run_id="test",
        generated_at=datetime.now(UTC),
        fixture_id="transaction_envelope",
        policy_version="envelope-1",
        checks=[
            Check(gate=gate, outcome="not_run", issue=Issue(code="pending", message="Pending"))
            for gate in GATES
        ],
    )
    for gate in GATES:
        record(report, gate, "pass", "pass", "Synthetic gate")
    finish_execution(report)
    assert report.disposition == "infra_error"

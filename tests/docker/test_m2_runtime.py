from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

import contractguard.verification.verify as verification
from contractguard.analysis import analyze
from contractguard.registry import load_fixture
from contractguard.verification.models import Approval, Backend, Reference, VerificationReport
from contractguard.verification.policy import PATCH_PATH, approve
from contractguard.verification.runner import BackendSession, Payloads, open_backend, stage_payloads
from contractguard.verification.sandbox import LABEL, Sandbox

FIXTURE = "transaction_envelope"


@pytest.fixture(scope="module")
def approval() -> Approval:
    report = analyze(FIXTURE)
    assert report.changes
    (change,) = report.changes.changes
    return approve(report, change.id, "Accept the registered response envelope in the local test")


@pytest.mark.parametrize(
    "reference", ["correct", "weak", None], ids=["correct", "weak", "generated"]
)
def test_reference_and_generated_candidates(
    approval: Approval,
    reference: Reference | None,
) -> None:
    result = verification.verify(FIXTURE, approval, reference=reference)
    assert result.targeted and result.targeted.counts, result.model_dump_json()
    assert result.full_suite and result.full_suite.counts
    assert result.targeted.counts.passed == 1
    assert result.full_suite.counts.passed == 2
    checks = {check.gate: check for check in result.checks}
    assert checks["independent_intent"].outcome == "pass"
    assert checks["cleanup"].outcome == "pass"
    assert checks["isolation"].outcome == "pass"
    assert all(checks[f"mutation_{item.mutant}"].evidence_sha256 for item in result.mutations)
    observed = {item.mutant: item.outcome for item in result.mutations}
    if reference == "weak":
        assert result.disposition == "rejected"
        assert checks["structure"].outcome == "fail"
        assert observed == {"wrong_id": "survived", "missing_transaction": "killed"}
    else:
        assert result.disposition == "verified_candidate", result.model_dump_json()
        assert {check.outcome for check in result.checks} == {"pass"}
        assert observed == {"wrong_id": "killed", "missing_transaction": "killed"}
    assert VerificationReport.model_validate_json(result.model_dump_json()) == result


def test_regressed_service_cannot_be_accepted_as_healthy(
    approval: Approval,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @contextmanager
    def regressed_backend(
        sandbox: Sandbox,
        payloads: Payloads,
        variant: Backend,
    ) -> Iterator[BackendSession]:
        with open_backend(sandbox, payloads, "wrong_id" if variant == "v2" else variant) as backend:
            yield backend

    monkeypatch.setattr(verification, "open_backend", regressed_backend)
    report = verification.verify(FIXTURE, approval, reference="correct")
    assert report.disposition == "rejected", report.model_dump_json()
    assert report.targeted is None
    assert any(check.issue.code == "healthy_v2_mismatch" for check in report.checks)


def assert_disposed(sandbox: Sandbox) -> None:
    query = ["--filter", f"label={LABEL}={sandbox.label}", "--quiet"]
    assert (
        sandbox.checked(["container", "ls", "--all", *query], "container_inventory").stdout == b""
    )
    assert sandbox.checked(["volume", "ls", *query], "volume_inventory").stdout == b""


def test_isolated_payload_and_socket_are_read_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CG_M2_TEST_CREDENTIAL", "synthetic-marker")
    fixture = load_fixture(FIXTURE)
    sandbox = Sandbox(tmp_path.resolve())
    payload = stage_payloads(sandbox.workspace, fixture, fixture.files[PATCH_PATH])
    program = """
import os
from pathlib import Path
from contractguard.verification.isolation import check_runtime
from contractguard.verification.container_client import fixture_client

check_runtime(readonly_channel=True)
assert "CG_M2_TEST_CREDENTIAL" not in os.environ
assert not Path("/payload/fixtures").exists()
assert not Path("/payload/oracle").exists()
assert not Path("/payload/patches").exists()
for place in (Path("/payload"), Path("/channel")):
    try:
        (place / "test-write").write_text("disposable")
    except OSError as error:
        assert error.errno == 30, error
    else:
        raise AssertionError("Unexpected write access")
with fixture_client() as client:
    assert client.get("/health").json() == {"status": "ok"}
print("isolation controls exercised")
"""
    with open_backend(sandbox, payload, "v2") as backend:
        with sandbox.container(payload.suite, backend.channel, ["-c", program]) as name:
            result = sandbox.checked(["container", "start", "--attach", name], "test_probe")
            assert result.stdout.strip() == b"isolation controls exercised"
    assert_disposed(sandbox)


def test_timed_out_container_is_removed_with_its_channel(tmp_path: Path) -> None:
    sandbox = Sandbox(tmp_path.resolve())
    payload = tmp_path / "payload"
    payload.mkdir()
    with sandbox.channel() as channel:
        program = "import time; print('started', flush=True); time.sleep(20)"
        with sandbox.container(payload, channel, ["-c", program]) as name:
            sandbox.stage_timeout = 2
            result = sandbox.invoke(["container", "start", "--attach", name])
            assert result.error == "timeout", result
            assert b"started" in result.stdout, result
        sandbox.stage_timeout = 15
    assert_disposed(sandbox)

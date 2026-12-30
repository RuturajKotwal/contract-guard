import json
from dataclasses import replace
from pathlib import Path

import pytest

from contractguard.analysis import analyze
from contractguard.llm import gateway
from contractguard.llm.models import MockCase, Reply
from contractguard.llm_cli import parse_replay
from contractguard.runs import export_patch, review, run
from contractguard.verification.models import Approval
from contractguard.verification.policy import ProposalContext, approve

FIXTURE = "transaction_envelope"


@pytest.fixture(scope="module")
def approval() -> Approval:
    analysis = analyze(FIXTURE)
    assert analysis.changes
    (change,) = analysis.changes.changes
    return approve(analysis, change.id, "Approve the synthetic response envelope")


def test_mock_replay_and_review_use_independent_docker_gates(
    tmp_path: Path,
    approval: Approval,
) -> None:
    result = run(FIXTURE, approval, root=tmp_path, record_replay=True)
    verification = result.verification
    assert verification.disposition == "verified_candidate", verification.model_dump_json()
    assert verification.candidate and verification.candidate.strategy == "llm"
    assert all(check.outcome == "pass" for check in verification.checks)
    directory = tmp_path / verification.run_id
    captured = parse_replay((directory / "replay.json").read_bytes())
    assert captured.proposal.confidence is None
    replayed = run(FIXTURE, approval, root=tmp_path, mode="replay", replay=captured)
    assert replayed.verification.disposition == "verified_candidate"
    assert replayed.verification.candidate
    assert replayed.verification.candidate.patch_sha256 == verification.candidate.patch_sha256
    assert all(item.outcome == "killed" for item in replayed.verification.mutations)
    assert (
        review(directory, verification.candidate.id, "accept", "Reviewed evidence").decision
        == "accept"
    )
    assert export_patch(directory) == verification.candidate.unified_diff
    with pytest.raises(FileExistsError):
        review(directory, verification.candidate.id, "reject", "Second decision")
    with (directory / "report.json").open("a") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="does not authorize"):
        export_patch(directory)


def test_weak_high_confidence_mock_fails_structural_gate_without_running_candidate(
    tmp_path: Path,
    approval: Approval,
) -> None:
    result = run(FIXTURE, approval, root=tmp_path, mock_case="weak", record_replay=True)
    verification = result.verification
    assert verification.disposition == "rejected"
    assert verification.candidate is None and verification.runner_image is None
    assert any(event.response_validation == "accepted" for event in result.events)
    assert any(
        check.gate == "structure" and check.outcome == "fail" for check in verification.checks
    )
    directory = tmp_path / verification.run_id
    persisted = json.loads((directory / "report.json").read_text())
    assert persisted["verification"]["candidate"] is None
    assert not (directory / "replay.json").exists()


def test_missing_change_approval_prevents_proposal(tmp_path: Path) -> None:
    result = run(FIXTURE, None, root=tmp_path)
    assert result.verification.disposition == "abstained"
    assert [event.kind for event in result.events] == ["verification_finished"]


def test_wrong_replacement_reaches_structure_and_is_never_corrected(
    tmp_path: Path, approval: Approval, monkeypatch: pytest.MonkeyPatch
) -> None:
    mock_reply = gateway.mock_reply

    def wrong_item(context: ProposalContext, case: MockCase, input_tokens: int) -> Reply:
        reply = mock_reply(context, case, input_tokens)
        assert reply.content is not None
        proposal = json.loads(reply.content)
        proposal["replacement_code"] = '    transactions = response.json()["other"]'
        return replace(reply, content=json.dumps(proposal))

    monkeypatch.setattr(gateway, "mock_reply", wrong_item)
    result = run(FIXTURE, approval, root=tmp_path, record_replay=True)
    report = result.verification
    gates = {check.gate: check.outcome for check in report.checks}
    assert any(event.response_validation == "accepted" for event in result.events)
    assert gates["patch_application"] == "pass" and gates["structure"] == "fail"
    assert report.disposition == "rejected"
    assert report.candidate is None and report.runner_image is None
    assert not (tmp_path / report.run_id / "replay.json").exists()

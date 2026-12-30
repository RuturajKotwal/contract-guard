"""Local M3 run, review and export records."""

import os
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from contractguard.contracts.oasdiff import DiffAdapter
from contractguard.llm.gateway import Event, Gateway
from contractguard.llm.ledger import Ledger
from contractguard.llm.models import (
    SCHEMA_VERSION,
    Limits,
    MockCase,
    Mode,
    ModelName,
    Proposal,
    Replay,
)
from contractguard.models import EvidenceModel
from contractguard.registry import REPO_ROOT, hash_bytes, json_bytes, load_fixture
from contractguard.verification.models import Approval, VerificationReport
from contractguard.verification.policy import PATCH_PATH, TARGET, Scope, apply_diff, rewrite
from contractguard.verification.verify import finish_execution, verify

RUNS = REPO_ROOT / "artifacts" / "runs"
LEDGER = REPO_ROOT / "artifacts" / "usage" / "m3.sqlite3"
MAX_REPORT_BYTES = 2 * 1024 * 1024
type Strategy = Literal["deterministic", "llm"]


class RunReport(EvidenceModel):
    schema_version: Literal["m3-run-1"] = "m3-run-1"
    strategy: Strategy
    mode: Mode | None = None
    model: ModelName | None = None
    limits: Limits | None = None
    verification: VerificationReport
    events: list[Event] = Field(default_factory=list)


class Review(EvidenceModel):
    schema_version: Literal["m3-review-1"] = "m3-review-1"
    at: datetime
    run_id: str
    candidate_id: str
    patch_sha256: str
    report_sha256: str
    decision: Literal["accept", "reject"]
    reason: str = Field(min_length=1, max_length=500)


def read_input(path: Path, limit: int) -> bytes:
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Expected a regular input file")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Input file exceeds the size limit")
    return data


def write_once(path: Path, contents: str) -> None:
    with path.open("x", encoding="utf-8") as file:
        file.write(contents + "\n")
        file.flush()
        os.fsync(file.fileno())


def run_directory(root: Path, run_id: str) -> Path:
    if str(UUID(run_id)) != run_id:
        raise ValueError("Expected a canonical run ID")
    return root / run_id


def run(
    fixture_id: str,
    approval: Approval | None,
    *,
    adapter: DiffAdapter | None = None,
    strategy: Strategy = "llm",
    mode: Mode = "mock",
    model: ModelName = "deepseek-flash",
    limits: Limits | None = None,
    allow_live: bool = False,
    mock_case: MockCase = "correct",
    replay: Replay | None = None,
    record_replay: bool = False,
    root: Path = RUNS,
    ledger_path: Path = LEDGER,
) -> RunReport:
    run_id = str(uuid4())
    directory = run_directory(root, run_id)
    directory.mkdir(parents=True, mode=0o700)
    events: list[Event] = []

    def emit(event: Event) -> None:
        with (directory / "events.jsonl").open("a", encoding="utf-8") as log:
            log.write(event.model_dump_json(exclude_none=True) + "\n")
            log.flush()
            os.fsync(log.fileno())
        events.append(event)

    gateway = (
        Gateway(
            mode=mode,
            model=model,
            limits=limits,
            ledger=Ledger(ledger_path),
            emit=emit,
            allow_live=allow_live,
            replay=replay,
            mock_case=mock_case,
        )
        if strategy == "llm"
        else None
    )
    verified = verify(fixture_id, approval, adapter=adapter, proposer=gateway, run_id=run_id)
    candidate = verified.candidate
    if gateway is not None:
        response = next(
            (event for event in reversed(events) if event.response_validation == "accepted"),
            None,
        )
        emit(
            Event(
                kind="verification_finished",
                run_id=run_id,
                change_id=approval.change_id if approval else None,
                candidate_id=candidate.id if candidate else None,
                request_id=response.request_id if response else None,
                model=model,
                mode=mode,
                gates={check.gate: check.outcome for check in verified.checks},
                code=next(
                    (
                        check.issue.code
                        for check in verified.checks
                        if check.outcome in {"fail", "error"}
                    ),
                    None,
                ),
                disposition=verified.disposition,
                latency_seconds=verified.duration_seconds,
            )
        )
    report = RunReport(
        strategy=strategy,
        mode=mode if gateway else None,
        model=model if gateway else None,
        limits=gateway.limits if gateway else None,
        verification=verified,
        events=events,
    )
    if (
        record_replay
        and gateway
        and gateway.context_sha256
        and candidate
        and verified.disposition == "verified_candidate"
    ):
        sanitized = Replay(
            model=model,
            context_sha256=gateway.context_sha256,
            proposal=Proposal(
                schema_version=SCHEMA_VERSION,
                change_id=candidate.change_id,
                path=candidate.path,
                unified_diff=candidate.unified_diff,
            ),
        )
        write_once(directory / "replay.json", sanitized.model_dump_json(indent=2))
    write_once(directory / "report.json", report.model_dump_json(indent=2))
    return report


def load_report(directory: Path) -> tuple[RunReport, str]:
    raw = read_input(directory / "report.json", MAX_REPORT_BYTES)
    result = RunReport.model_validate_json(raw)
    if result.verification.run_id != directory.name:
        raise ValueError("Run identity differs from the report")
    return result, hash_bytes(raw)


def review(
    directory: Path, candidate_id: str, decision: Literal["accept", "reject"], reason: str
) -> Review:
    report, fingerprint = load_report(directory)
    candidate = report.verification.candidate
    if candidate is None or candidate.id != candidate_id or not reason.strip():
        raise ValueError("Candidate or review reason does not match the run")
    if decision == "accept":
        assert_exportable(report.verification)
    result = Review(
        at=datetime.now(UTC),
        run_id=report.verification.run_id,
        candidate_id=candidate.id,
        patch_sha256=candidate.patch_sha256,
        report_sha256=fingerprint,
        decision=decision,
        reason=reason,
    )
    write_once(directory / "review.json", result.model_dump_json(indent=2))
    return result


def assert_exportable(verified: VerificationReport) -> None:
    if verified.disposition != "verified_candidate":
        raise ValueError("A verified candidate is required for export")
    checked = verified.model_copy()
    finish_execution(checked)
    if (
        checked.disposition != "verified_candidate"
        or not verified.candidate
        or not verified.approval
    ):
        raise ValueError("Verification evidence is incomplete")
    candidate = verified.candidate
    approval = verified.approval
    fixture = load_fixture(verified.fixture_id)
    patch_hash = hash_bytes(candidate.unified_diff.encode())
    if (
        fixture.manifest_sha256 != approval.manifest_sha256
        or fixture.manifest.sha256[fixture.manifest.old_spec] != approval.old_spec_sha256
        or fixture.manifest.sha256[fixture.manifest.new_spec] != approval.new_spec_sha256
        or patch_hash != candidate.patch_sha256
        or candidate.id
        != hash_bytes(json_bytes([fixture.manifest_sha256, approval.change_id, patch_hash]))
        or candidate.change_id != approval.change_id
        or candidate.path != PATCH_PATH
    ):
        raise ValueError("The reviewed candidate or input revision has changed")
    source = fixture.files[PATCH_PATH]
    scope = Scope(approval.change_id, PATCH_PATH, TARGET, "get", "/transactions", "items")
    if apply_diff(source, candidate.unified_diff, PATCH_PATH) != rewrite(source, scope):
        raise ValueError("The reviewed patch does not match the authorized edit")


def export_patch(directory: Path) -> str:
    report, fingerprint = load_report(directory)
    accepted = Review.model_validate_json(read_input(directory / "review.json", 4096))
    assert_exportable(report.verification)
    candidate = report.verification.candidate
    assert candidate is not None
    if (
        accepted.decision != "accept"
        or accepted.report_sha256 != fingerprint
        or accepted.candidate_id != candidate.id
        or accepted.patch_sha256 != candidate.patch_sha256
        or accepted.run_id != report.verification.run_id
    ):
        raise ValueError("The review does not authorize this report and patch")
    return candidate.unified_diff

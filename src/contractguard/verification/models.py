from datetime import datetime
from typing import Literal

from pydantic import Field

from contractguard.models import EvidenceModel, ExecutionEvidence, Issue
from contractguard.registry import Sha256

type Reference = Literal["correct", "weak"]
type Backend = Literal["v2", "wrong_id", "missing_transaction"]
type VerificationDisposition = Literal[
    "verified_candidate", "rejected", "abstained", "infra_error", "no_change_needed"
]


class Approval(EvidenceModel):
    schema_version: Literal[1] = 1
    fixture_id: str
    manifest_sha256: Sha256
    old_spec_sha256: Sha256
    new_spec_sha256: Sha256
    change_set_id: str
    change_id: str
    reason: str = Field(min_length=1, max_length=500)


class Candidate(EvidenceModel):
    id: str
    strategy: Literal["deterministic", "reference", "submitted", "llm"]
    strategy_version: str
    change_id: str
    path: str
    patch_sha256: Sha256
    unified_diff: str


class Check(EvidenceModel):
    gate: str
    outcome: Literal["pass", "fail", "error", "not_run"]
    issue: Issue
    evidence_sha256: Sha256 | None = None


class Mutation(EvidenceModel):
    mutant: str
    outcome: Literal["killed", "survived", "inconclusive"]
    execution: ExecutionEvidence


class VerificationReport(EvidenceModel):
    schema_version: Literal[1] = 1
    run_id: str
    generated_at: datetime
    fixture_id: str
    analysis_run_id: str | None = None
    disposition: VerificationDisposition = "infra_error"
    policy_version: str
    duration_seconds: float = 0
    approval: Approval | None = None
    candidate: Candidate | None = None
    workspace_sha256: Sha256 | None = None
    runner_image: str | None = None
    runner_limits: dict[str, int | float] = Field(default_factory=dict)
    baseline: ExecutionEvidence | None = None
    targeted: ExecutionEvidence | None = None
    full_suite: ExecutionEvidence | None = None
    checks: list[Check]
    mutations: list[Mutation] = Field(default_factory=list)

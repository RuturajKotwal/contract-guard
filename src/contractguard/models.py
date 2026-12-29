"""Versioned contracts for deterministic analysis evidence."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

type Disposition = Literal[
    "awaiting_change_approval",
    "no_change_needed",
    "abstained",
    "baseline_failed",
    "invalid_input",
    "unsupported_input",
    "infra_error",
]
type Category = Literal[
    "response_envelope", "endpoint_path_rename", "required_request_field", "unsupported"
]


class EvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Issue(EvidenceModel):
    code: str
    message: str


class Operation(EvidenceModel):
    method: str
    path: str


class Change(EvidenceModel):
    id: str
    category: Category
    severity: Literal["breaking", "warning"]
    operation: Operation | None
    new_operation: Operation | None = None
    old_pointer: str | None = None
    new_pointer: str | None = None
    before: JsonValue = None
    after: JsonValue = None
    envelope_field: str | None = None
    engine_rule: str
    reported_path: str | None = None
    reported_method: str | None = None
    rationale: str


class SpecIdentity(EvidenceModel):
    path: str
    raw_sha256: str
    normalized_sha256: str
    openapi: str


class ChangeSet(EvidenceModel):
    id: str
    old_spec: SpecIdentity
    new_spec: SpecIdentity
    engine: str
    engine_version: str
    duration_seconds: float
    changes: list[Change]
    validation_warnings: list[Issue] = Field(default_factory=list)


class TestPhase(EvidenceModel):
    phase: Literal["setup", "call", "teardown"]
    outcome: Literal["passed", "failed", "skipped"]
    expected_failure: bool
    detail: str | None
    failure_location: str | None


class TestObservation(EvidenceModel):
    node_id: str
    status: Literal["passed", "failed", "skipped", "error"]
    phases: list[TestPhase]


class TestCounts(EvidenceModel):
    collected: int
    passed: int
    failed: int
    skipped: int
    errors: int


class ExecutionEvidence(EvidenceModel):
    variant: str
    status: Literal["passed", "failed", "incomplete", "infra_error"]
    exit_code: int | None
    duration_seconds: float
    counts: TestCounts | None = None
    tests: list[TestObservation] = Field(default_factory=list)
    collection_errors: list[str] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    issue: Issue | None = None


class ImpactMapping(EvidenceModel):
    change_id: str
    node_id: str
    relative_path: str
    function: str
    confidence: Literal["direct", "heuristic"]
    matched_operation: Operation
    source_line: int
    observed_v2_failure: bool
    rationale: str


class ImpactReport(EvidenceModel):
    mappings: list[ImpactMapping]
    unmapped_change_ids: list[str]
    unmapped_failure_node_ids: list[str]
    uncertain_change_ids: list[str]
    uncertain_failure_node_ids: list[str]


class AnalysisReport(EvidenceModel):
    schema_version: Literal[1] = 1
    run_id: str
    generated_at: datetime
    fixture_id: str
    manifest_sha256: str | None = None
    input_sha256: dict[str, str] = Field(default_factory=dict)
    disposition: Disposition
    issues: list[Issue] = Field(default_factory=list)
    changes: ChangeSet | None = None
    baseline: ExecutionEvidence | None = None
    updated: ExecutionEvidence | None = None
    impact: ImpactReport | None = None

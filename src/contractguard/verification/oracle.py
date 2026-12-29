"""Independent checks for the healthy V2 response and the two seeded regressions."""

from copy import deepcopy
from typing import Literal

from pydantic import JsonValue

from contractguard.contracts.specs import load_spec
from contractguard.models import EvidenceModel, ExecutionEvidence
from contractguard.registry import Fixture
from contractguard.verification.models import Backend
from contractguard.verification.runner import ServiceObservation

type Mutant = Literal["wrong_id", "missing_transaction"]
MUTANTS: dict[Mutant, str] = {
    "wrong_id": "unexpected transaction identities",
    "missing_transaction": "expected two transactions",
}


class Intent(EvidenceModel):
    status_code: int
    transactions: list[dict[str, JsonValue]]
    next_cursor: str | None


def load_intent(fixture: Fixture) -> Intent:
    intent = Intent.model_validate_json(fixture.files[fixture.manifest.oracle])
    if len(intent.transactions) != 2 or any(
        not isinstance(row.get("id"), str) for row in intent.transactions
    ):
        raise ValueError("Invalid intent for the registered transaction fixture")
    return intent


def expected_business_body(intent: Intent, variant: Backend) -> dict[str, JsonValue]:
    rows = deepcopy(intent.transactions)
    if variant == "wrong_id":
        rows[0]["id"] = "settlement-999"
    elif variant == "missing_transaction":
        rows.pop()
    items: list[JsonValue] = list(rows)
    return {"items": items, "next_cursor": intent.next_cursor}


def observes_expected_backend(
    fixture: Fixture,
    intent: Intent,
    variant: Backend,
    observation: ServiceObservation,
) -> bool:
    spec = load_spec(fixture.manifest.new_spec, fixture.files[fixture.manifest.new_spec])
    expected = expected_business_body(intent, variant)
    return (
        observation.health_status == 200
        and observation.health_body == {"status": "ok"}
        and observation.spec_status == 200
        and observation.spec == spec.document
        and observation.status == intent.status_code
        and observation.body == expected
        and (variant == "v2" or expected != expected_business_body(intent, "v2"))
    )


def is_expected_kill(execution: ExecutionEvidence, target: str, assertion: str) -> bool:
    if execution.status != "failed" or execution.exit_code != 1 or len(execution.tests) != 1:
        return False
    (observed,) = execution.tests
    path = target.partition("::")[0]
    return (
        observed.node_id == target
        and observed.status == "failed"
        and any(
            phase.phase == "call"
            and phase.outcome == "failed"
            and not phase.expected_failure
            and bool(
                phase.detail and phase.detail.splitlines()[0] == f"AssertionError: {assertion}"
            )
            and bool(
                phase.failure_location and phase.failure_location.startswith(f"<workspace>/{path}:")
            )
            for phase in observed.phases
        )
    )

"""One fail-closed deterministic verification attempt."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Literal
from uuid import uuid4

from contractguard.analysis import analyze
from contractguard.contracts.oasdiff import DiffAdapter
from contractguard.errors import AnalysisError
from contractguard.models import ExecutionEvidence, Issue
from contractguard.registry import (
    REPO_ROOT,
    Fixture,
    hash_bytes,
    json_bytes,
    load_fixture,
    read_registered_file,
)
from contractguard.verification.models import (
    Approval,
    Candidate,
    Check,
    Mutation,
    Reference,
    VerificationReport,
)
from contractguard.verification.oracle import (
    MUTANTS,
    Intent,
    is_expected_kill,
    load_intent,
    observes_expected_backend,
)
from contractguard.verification.policy import (
    POLICY_VERSION,
    Refusal,
    Scope,
    apply_diff,
    authorize,
    make_diff,
    rewrite,
)
from contractguard.verification.runner import Payloads, open_backend, stage_payloads
from contractguard.verification.sandbox import RUN_TIMEOUT, STAGE_TIMEOUT, RunnerError, Sandbox

REFERENCES = {
    "correct": "3356f5b117c644de31309d8a39a84ef7da2b76c468ae3207b442145dc754f211",
    "weak": "3deb92f1b60dd7019935074fad9a25cb5df1bfc1e6e9600d6719486436dcb5c9",
}
GATES = (
    "baseline",
    "authorization",
    "patch_application",
    "structure",
    "isolation",
    "independent_intent",
    "targeted",
    "full_suite",
    *(f"mutation_{name}" for name in MUTANTS),
    "cleanup",
)


def record(
    report: VerificationReport,
    gate: str,
    outcome: Literal["pass", "fail", "error"],
    code: str,
    message: str,
    *,
    digest: str | None = None,
) -> None:
    for check in report.checks:
        if check.gate == gate:
            check.outcome = outcome
            check.issue = Issue(code=code, message=message)
            check.evidence_sha256 = digest
            return
    raise ValueError(f"Unknown verification gate {gate}")


def record_suite(report: VerificationReport, gate: str, result: ExecutionEvidence) -> None:
    if result.status == "passed":
        record(report, gate, "pass", "suite_passed", "The expected suite passed")
    elif result.status == "infra_error":
        issue = result.issue or Issue(code="suite_error", message="Missing suite evidence")
        record(report, gate, "error", issue.code, issue.message)
    else:
        record(report, gate, "fail", "suite_failed", "The expected suite did not pass completely")


def execute(
    report: VerificationReport,
    fixture: Fixture,
    scope: Scope,
    repaired: bytes,
    stage_timeout: float,
    run_timeout: float,
) -> None:
    try:
        intent = load_intent(fixture)
    except ValueError:
        record(report, "independent_intent", "error", "invalid_oracle", "Pinned intent is invalid")
        return
    try:
        with TemporaryDirectory(prefix="contractguard-m2-") as directory:
            workspace = Path(directory).resolve()
            sandbox = Sandbox(workspace, stage_timeout=stage_timeout, run_timeout=run_timeout)
            report.runner_image = sandbox.image
            report.runner_limits = sandbox.limits()
            payloads = stage_payloads(workspace, fixture, repaired)
            report.workspace_sha256 = payloads.sha256
            run_gates(report, sandbox, payloads, fixture, scope, intent)
        record(
            report,
            "cleanup",
            "pass",
            "resources_removed",
            "Runner containers, channels and workspaces removed",
        )
    except RunnerError as exc:
        gate = "cleanup" if exc.code == "runner_cleanup_failed" else "isolation"
        record(report, gate, "error", exc.code, str(exc))
    except (OSError, AnalysisError) as exc:
        code = exc.issue.code if isinstance(exc, AnalysisError) else "runner_workspace_io"
        record(
            report, "isolation", "error", code, "Runner input or workspace evidence was unavailable"
        )


def run_gates(
    report: VerificationReport,
    sandbox: Sandbox,
    payloads: Payloads,
    fixture: Fixture,
    scope: Scope,
    intent: Intent,
) -> None:
    with open_backend(sandbox, payloads, "v2") as backend:
        observation = backend.observation
        digest = hash_bytes(json_bytes(observation.model_dump(mode="json")))
        if not observes_expected_backend(fixture, intent, "v2", observation):
            record(
                report,
                "independent_intent",
                "fail",
                "healthy_v2_mismatch",
                "Healthy V2 disagrees with the pinned contract or intent",
                digest=digest,
            )
            return
        record(
            report,
            "independent_intent",
            "pass",
            "healthy_v2_matches_intent",
            "Observed V2 response, health and contract match the independent inputs",
            digest=digest,
        )
        report.targeted = backend.execute([scope.target], target=scope.target)
        record_suite(report, "targeted", report.targeted)
        report.full_suite = backend.execute(fixture.manifest.expected_node_ids)
        record_suite(report, "full_suite", report.full_suite)
    if report.targeted.status != "passed" or report.full_suite.status != "passed":
        return

    for variant, assertion in MUTANTS.items():
        gate = f"mutation_{variant}"
        with open_backend(sandbox, payloads, variant) as backend:
            observation = backend.observation
            digest = hash_bytes(json_bytes(observation.model_dump(mode="json")))
            if not observes_expected_backend(fixture, intent, variant, observation):
                record(
                    report,
                    gate,
                    "error",
                    "invalid_mutant_observation",
                    "The independently observed mutant did not match its expected behavior",
                    digest=digest,
                )
                continue
            result = backend.execute([scope.target], target=scope.target)
        if is_expected_kill(result, scope.target, assertion):
            report.mutations.append(Mutation(mutant=variant, outcome="killed", execution=result))
            record(
                report,
                gate,
                "pass",
                "mutant_killed",
                "The required candidate assertion failed",
                digest=digest,
            )
        elif result.status == "passed":
            report.mutations.append(Mutation(mutant=variant, outcome="survived", execution=result))
            record(
                report,
                gate,
                "fail",
                "mutant_survived",
                "The candidate suite passed against the regression",
                digest=digest,
            )
        else:
            report.mutations.append(
                Mutation(mutant=variant, outcome="inconclusive", execution=result)
            )
            record(
                report,
                gate,
                "error",
                "mutation_inconclusive",
                "The required assertion failure was absent or the execution was incomplete",
                digest=digest,
            )
    if all(mutation.execution.status in {"passed", "failed"} for mutation in report.mutations):
        record(
            report,
            "isolation",
            "pass",
            "runtime_controls_observed",
            "Both service and suite entry points checked the enforced isolation controls",
        )


def finish_execution(report: VerificationReport) -> None:
    gates = {check.gate: check for check in report.checks}
    outcomes = {check.outcome for check in report.checks}
    if "error" in outcomes:
        report.disposition = "infra_error"
    elif "fail" in outcomes:
        report.disposition = "rejected"
    elif (
        outcomes == {"pass"}
        and len(gates) == len(report.checks) == len(GATES)
        and gates.keys() == set(GATES)
        and all(
            gates[key].evidence_sha256
            for key in ("independent_intent", *(f"mutation_{name}" for name in MUTANTS))
        )
        and report.approval
        and report.baseline
        and report.baseline.status == "passed"
        and report.runner_image
        and report.workspace_sha256
        and report.candidate
        and report.targeted
        and report.targeted.status == "passed"
        and report.full_suite
        and report.full_suite.status == "passed"
        and {mutation.mutant for mutation in report.mutations if mutation.outcome == "killed"}
        == MUTANTS.keys()
    ):
        report.disposition = "verified_candidate"
    else:
        report.disposition = "infra_error"


def prepare_candidate(
    report: VerificationReport,
    root: Path,
    fixture: Fixture,
    scope: Scope,
    reference: Reference | None,
    submitted: str | None,
) -> bytes | None:
    original = fixture.files[scope.path]
    try:
        expected = rewrite(original, scope)
    except Refusal as exc:
        report.disposition = "abstained"
        record(report, "structure", "fail", exc.code, str(exc))
        return None

    strategy: Literal["deterministic", "reference", "submitted"]
    try:
        if reference is not None:
            data = read_registered_file(root, f"{fixture.location}/patches/{reference}.patch")
            if hash_bytes(data) != REFERENCES[reference]:
                raise Refusal("reference_drift", "The protected reference patch digest differs")
            diff, strategy = data.decode("utf-8"), "reference"
        elif submitted is not None:
            diff, strategy = submitted, "submitted"
        else:
            diff, strategy = make_diff(original, expected, scope.path), "deterministic"
        repaired = apply_diff(original, diff, scope.path)
    except (Refusal, UnicodeError) as exc:
        report.disposition = "rejected"
        record(
            report, "patch_application", "fail", getattr(exc, "code", "patch_encoding"), str(exc)
        )
        return None
    except AnalysisError as exc:
        report.disposition = "infra_error"
        record(report, "patch_application", "error", exc.issue.code, exc.issue.message)
        return None

    patch_hash = hash_bytes(diff.encode())
    report.candidate = Candidate(
        id=hash_bytes(json_bytes([fixture.manifest_sha256, scope.change_id, patch_hash])),
        strategy=strategy,
        strategy_version=POLICY_VERSION,
        change_id=scope.change_id,
        path=scope.path,
        patch_sha256=patch_hash,
        unified_diff=diff,
    )
    record(
        report,
        "patch_application",
        "pass",
        "patch_applies",
        "One scoped text hunk matched the original",
    )
    hunk = diff.splitlines()[3:]
    minimal = (
        sum(line.startswith("+") for line in hunk)
        == sum(line.startswith("-") for line in hunk)
        == 1
    )
    if repaired == expected and minimal:
        record(
            report,
            "structure",
            "pass",
            "only_envelope_access_changed",
            "The approved accessor edit preserved all other test bytes",
        )
    else:
        record(
            report,
            "structure",
            "fail",
            "unapproved_test_edit",
            "The patch exceeds the single authorized accessor edit",
        )
        if reference != "weak":
            report.disposition = "rejected"
            return None
        # The digest-pinned M0 reference also runs as a diagnostic after policy rejection.
    return repaired


def verify(
    fixture_id: str,
    approval: Approval | None,
    *,
    adapter: DiffAdapter | None = None,
    root: Path = REPO_ROOT,
    reference: Reference | None = None,
    patch: str | None = None,
    stage_timeout: float = STAGE_TIMEOUT,
    run_timeout: float = RUN_TIMEOUT,
) -> VerificationReport:
    start = monotonic()
    report = VerificationReport(
        run_id=str(uuid4()),
        generated_at=datetime.now(UTC),
        fixture_id=fixture_id,
        policy_version=POLICY_VERSION,
        approval=approval,
        checks=[
            Check(gate=gate, outcome="not_run", issue=Issue(code="not_run", message="Gate not run"))
            for gate in GATES
        ],
    )
    try:
        _verify(report, adapter, root, reference, patch, stage_timeout, run_timeout)
    finally:
        report.duration_seconds = monotonic() - start
    return report


def _verify(
    report: VerificationReport,
    adapter: DiffAdapter | None,
    root: Path,
    reference: Reference | None,
    patch: str | None,
    stage_timeout: float,
    run_timeout: float,
) -> None:
    if reference is not None and patch is not None:
        record(
            report,
            "authorization",
            "fail",
            "conflicting_candidate_inputs",
            "Choose one candidate source",
        )
        report.disposition = "abstained"
        return
    if report.approval is None:
        record(
            report,
            "authorization",
            "fail",
            "approval_required",
            "An explicit contract-change approval is required",
        )
        report.disposition = "abstained"
        return

    analysis = analyze(report.fixture_id, adapter=adapter, root=root)
    report.analysis_run_id = analysis.run_id
    report.baseline = analysis.baseline
    if report.baseline is not None:
        record_suite(report, "baseline", report.baseline)
    elif analysis.disposition == "infra_error":
        issue = analysis.issues[-1]
        record(report, "baseline", "error", issue.code, issue.message)
    if analysis.disposition == "no_change_needed":
        report.disposition = "no_change_needed"
        return
    if analysis.disposition != "awaiting_change_approval":
        issue = analysis.issues[-1]
        report.disposition = "infra_error" if analysis.disposition == "infra_error" else "abstained"
        record(
            report,
            "authorization",
            "error" if report.disposition == "infra_error" else "fail",
            issue.code,
            issue.message,
        )
        return

    try:
        fixture = load_fixture(report.fixture_id, root)
        scope = authorize(analysis, fixture, report.approval)
    except Refusal as exc:
        report.disposition = "abstained"
        record(report, "authorization", "fail", exc.code, str(exc))
        return
    except AnalysisError as exc:
        report.disposition = "infra_error" if exc.disposition == "infra_error" else "abstained"
        record(
            report,
            "authorization",
            "error" if report.disposition == "infra_error" else "fail",
            exc.issue.code,
            exc.issue.message,
        )
        return
    record(
        report,
        "authorization",
        "pass",
        "approval_bound",
        "Explicit change authorization matches the current input hashes",
    )

    repaired = prepare_candidate(report, root, fixture, scope, reference, patch)
    if repaired is not None:
        execute(report, fixture, scope, repaired, stage_timeout, run_timeout)
        finish_execution(report)

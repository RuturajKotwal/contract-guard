"""Coordinate deterministic analysis of a registered development fixture."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from contractguard.contracts.changes import normalize_changes
from contractguard.contracts.oasdiff import DiffAdapter, Oasdiff
from contractguard.contracts.specs import load_spec
from contractguard.errors import AnalysisError
from contractguard.execution import run_tests
from contractguard.impact import analyze_impact
from contractguard.models import AnalysisReport, Disposition, Issue
from contractguard.registry import REPO_ROOT, load_fixture


def finish(
    report: AnalysisReport, disposition: Disposition, code: str, message: str
) -> AnalysisReport:
    report.disposition = disposition
    report.issues.append(Issue(code=code, message=message))
    return report


def analyze(
    fixture_id: str,
    *,
    adapter: DiffAdapter | None = None,
    root: Path = REPO_ROOT,
) -> AnalysisReport:
    report = AnalysisReport(
        run_id=str(uuid4()),
        generated_at=datetime.now(UTC),
        fixture_id=fixture_id,
        disposition="infra_error",
    )
    try:
        fixture = load_fixture(fixture_id, root)
        manifest = fixture.manifest
        report.manifest_sha256 = fixture.manifest_sha256
        report.input_sha256 = manifest.sha256
        old = load_spec(manifest.old_spec, fixture.files[manifest.old_spec])
        new = load_spec(manifest.new_spec, fixture.files[manifest.new_spec])
        evidence = (adapter if adapter is not None else Oasdiff()).compare(old, new)
        report.changes = normalize_changes(evidence, old, new, manifest.path_renames)
    except AnalysisError as error:
        return finish(report, error.disposition, error.issue.code, error.issue.message)

    baseline = run_tests(fixture, manifest.baseline_variant)
    report.baseline = baseline
    if baseline.issue is not None:
        report.issues.append(baseline.issue)
    if baseline.status == "infra_error":
        return finish(
            report, "infra_error", "baseline_infrastructure", "Baseline evidence is incomplete"
        )
    if baseline.status != "passed":
        return finish(
            report,
            "baseline_failed",
            "unhealthy_baseline",
            "The baseline test suite is not healthy",
        )

    updated = run_tests(fixture, manifest.updated_variant)
    report.updated = updated
    if updated.issue is not None:
        report.issues.append(updated.issue)
    if updated.status == "infra_error":
        return finish(
            report,
            "infra_error",
            "updated_infrastructure",
            "Updated-service evidence is incomplete",
        )
    if updated.status == "incomplete":
        return finish(
            report, "abstained", "incomplete_updated_suite", "Updated-service tests did not all run"
        )

    changes = report.changes.changes
    try:
        impact = analyze_impact(fixture, changes, updated)
    except (SyntaxError, ValueError):
        return finish(
            report, "infra_error", "impact_source_error", "Cannot analyze the pinned test source"
        )
    report.impact = impact
    if any(change.category == "unsupported" for change in changes):
        return finish(
            report,
            "abstained",
            "unsupported_contract_change",
            "At least one breaking finding is unsupported",
        )
    if not changes:
        if updated.status == "passed":
            return finish(
                report,
                "no_change_needed",
                "healthy_suites",
                "Both suites passed with no breaking findings",
            )
        return finish(
            report,
            "abstained",
            "failure_without_breaking_change",
            "Updated-service failures have no matching breaking contract evidence",
        )
    if impact.uncertain_change_ids or impact.uncertain_failure_node_ids:
        return finish(
            report,
            "abstained",
            "uncertain_impact",
            "At least one change or failure lacks an unambiguous direct association",
        )
    return finish(
        report,
        "awaiting_change_approval",
        "change_review_required",
        "Breaking findings and observed failures have direct static associations for review",
    )

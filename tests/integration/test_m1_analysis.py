import json
import shutil
from pathlib import Path

import pytest

from contractguard.analysis import analyze
from contractguard.contracts.oasdiff import Oasdiff
from contractguard.models import AnalysisReport
from contractguard.registry import REGISTRY, REPO_ROOT, hash_bytes

FIXTURE = "transaction_envelope"
HEALTH = "tests/test_health.py"
TRANSACTIONS = "tests/test_transactions.py"
AFFECTED = f"{TRANSACTIONS}::test_lists_transactions"


@pytest.fixture
def copied_fixture(tmp_path: Path) -> Path:
    relative = REGISTRY[FIXTURE]
    return shutil.copytree(REPO_ROOT / relative, tmp_path / relative)


def patch_fixture_file(fixture: Path, name: str, content: bytes) -> None:
    path = fixture / name
    path.write_bytes(content)
    manifest_path = fixture / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["sha256"][name] = hash_bytes(content)
    manifest_path.write_text(json.dumps(manifest))


def test_real_fixture_report_and_stable_ids() -> None:
    report = analyze(FIXTURE)
    assert report.disposition == "awaiting_change_approval", report.model_dump_json()
    assert report.changes and report.baseline and report.updated and report.impact
    assert report.changes.engine_version == "1.46.0"
    (change,) = report.changes.changes
    assert change.category == "response_envelope"
    assert change.severity == "breaking"
    assert change.operation and change.operation.model_dump() == {
        "method": "GET",
        "path": "/transactions",
    }
    schema_pointer = "/paths/~1transactions/get/responses/200/content/application~1json/schema"
    assert change.old_pointer == change.new_pointer == schema_pointer
    assert isinstance(change.before, dict) and change.before["type"] == "array"
    assert isinstance(change.after, dict) and change.after["type"] == "object"
    assert change.envelope_field == "items"
    assert report.baseline.exit_code == 0
    assert report.baseline.counts and report.baseline.counts.model_dump() == {
        "collected": 2,
        "passed": 2,
        "failed": 0,
        "skipped": 0,
        "errors": 0,
    }
    assert report.updated.exit_code == 1
    assert report.updated.counts and report.updated.counts.failed == 1
    (failed,) = (test for test in report.updated.tests if test.status == "failed")
    assert failed.node_id == AFFECTED
    assert failed.phases[1].detail and "expected a transaction list" in failed.phases[1].detail
    assert failed.phases[1].failure_location
    (mapping,) = report.impact.mappings
    assert mapping.change_id == change.id
    assert mapping.node_id == AFFECTED and mapping.confidence == "direct"
    assert mapping.observed_v2_failure
    assert report.impact.uncertain_failure_node_ids == []
    assert AnalysisReport.model_validate_json(report.model_dump_json()) == report

    repeat = analyze(FIXTURE)
    assert repeat.changes and repeat.run_id != report.run_id
    assert repeat.changes.id == report.changes.id
    assert repeat.changes.changes[0].id == change.id


@pytest.mark.parametrize(
    ("variant", "disposition", "reason"),
    [
        ("v1", "no_change_needed", "healthy_suites"),
        ("v2", "abstained", "failure_without_breaking_change"),
    ],
)
def test_unchanged_specs_still_require_healthy_suites(
    copied_fixture: Path, tmp_path: Path, variant: str, disposition: str, reason: str
) -> None:
    path = copied_fixture / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["new_spec"] = manifest["old_spec"]
    manifest["updated_variant"] = variant
    del manifest["sha256"]["specs/v2.json"]
    path.write_text(json.dumps(manifest))
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == disposition, report.model_dump_json()
    assert report.issues[-1].code == reason
    assert report.changes and report.changes.changes == []
    assert report.updated and report.updated.status == ("passed" if variant == "v1" else "failed")


def test_broken_baseline_stops_before_updated_suite(copied_fixture: Path, tmp_path: Path) -> None:
    source = (copied_fixture / HEALTH).read_bytes().replace(b"== 200", b"== 201")
    patch_fixture_file(copied_fixture, HEALTH, source)
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "baseline_failed"
    assert report.baseline and report.baseline.counts and report.baseline.counts.failed == 1
    assert report.updated is None and report.impact is None


def test_setup_error_is_infrastructure_failure(copied_fixture: Path, tmp_path: Path) -> None:
    name = "tests/conftest.py"
    source = (
        (copied_fixture / name)
        .read_bytes()
        .replace(
            b"    variant = ", b"    raise RuntimeError('broken fixture setup')\n    variant = "
        )
    )
    patch_fixture_file(copied_fixture, name, source)
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "infra_error"
    assert report.baseline and report.baseline.counts and report.baseline.counts.errors == 2
    assert report.baseline.tests[0].phases[0].detail == "RuntimeError: broken fixture setup"
    assert report.updated is None


def test_dynamic_route_leaves_failure_and_change_unmapped(
    copied_fixture: Path, tmp_path: Path
) -> None:
    source = (
        (copied_fixture / TRANSACTIONS)
        .read_bytes()
        .replace(
            b'    response = client.get("/transactions")',
            b'    path = "/transactions"\n    response = client.get(path)',
        )
    )
    patch_fixture_file(copied_fixture, TRANSACTIONS, source)
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "abstained"
    assert report.issues[-1].code == "uncertain_impact"
    assert report.impact and report.changes
    assert report.impact.unmapped_failure_node_ids == [AFFECTED]
    assert report.impact.unmapped_change_ids == [report.changes.changes[0].id]


def test_unsupported_breaking_change_is_explicit(copied_fixture: Path, tmp_path: Path) -> None:
    name = "specs/v2.json"
    spec = json.loads((copied_fixture / name).read_text())
    spec["components"]["schemas"]["Transaction"]["properties"]["id"]["type"] = "integer"
    patch_fixture_file(copied_fixture, name, json.dumps(spec).encode())
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "abstained"
    assert report.issues[-1].code == "unsupported_contract_change"
    assert report.changes and report.changes.changes[0].category == "unsupported"


def test_missing_binary_is_classified(tmp_path: Path) -> None:
    report = analyze(FIXTURE, adapter=Oasdiff(str(tmp_path / "missing")))
    assert report.disposition == "infra_error"
    assert report.issues[0].code == "diff_tool_missing"
    assert report.baseline is None


def test_manifest_digest_catches_input_drift(copied_fixture: Path, tmp_path: Path) -> None:
    (copied_fixture / HEALTH).write_text("unexpected rewrite\n")
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "invalid_input"
    assert report.issues[0].code == "fixture_digest_mismatch"


def test_unregistered_id_is_invalid_even_when_it_names_a_file() -> None:
    report = analyze("../../PROJECT.md")
    assert report.disposition == "invalid_input"
    assert report.issues[0].code == "unknown_fixture"


def test_unrelated_v2_failure_keeps_analysis_ambiguous(
    copied_fixture: Path, tmp_path: Path
) -> None:
    source = b"import os\n" + (copied_fixture / HEALTH).read_bytes()
    source = source.replace(
        b"    assert response.status_code == 200",
        b'    updated = os.environ["CONTRACTGUARD_FIXTURE_VARIANT"] == "v2"\n'
        b"    assert response.status_code == (201 if updated else 200)",
    )
    patch_fixture_file(copied_fixture, HEALTH, source)
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "abstained"
    assert report.issues[-1].code == "uncertain_impact"
    assert report.impact
    assert report.impact.unmapped_failure_node_ids == [f"{HEALTH}::test_health"]
    assert {mapping.node_id for mapping in report.impact.mappings} == {AFFECTED}


def test_missing_collection_matches_neither_healthy_nor_test_failure(
    copied_fixture: Path,
    tmp_path: Path,
) -> None:
    source = (copied_fixture / HEALTH).read_bytes().replace(b"def test_health(", b"def helper(")
    patch_fixture_file(copied_fixture, HEALTH, source)
    report = analyze(FIXTURE, root=tmp_path)
    assert report.disposition == "infra_error"
    assert report.baseline and report.baseline.exit_code == 0
    assert report.issues[0].code == "pytest_inventory_mismatch"

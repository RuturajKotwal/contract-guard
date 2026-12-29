import pytest

from contractguard.analysis import analyze
from contractguard.models import AnalysisReport
from contractguard.registry import REPO_ROOT, Fixture, load_fixture
from contractguard.verification.models import Approval, VerificationReport
from contractguard.verification.policy import (
    PATCH_PATH,
    Refusal,
    apply_diff,
    approve,
    authorize,
    make_diff,
    rewrite,
)
from contractguard.verification.verify import verify

FIXTURE = "transaction_envelope"


def outcomes(report: VerificationReport) -> dict[str, tuple[str, str]]:
    return {entry.gate: (entry.outcome, entry.issue.code) for entry in report.checks}


@pytest.fixture(scope="module")
def reviewed() -> tuple[AnalysisReport, Fixture, Approval]:
    report = analyze(FIXTURE)
    assert report.changes is not None
    (change,) = report.changes.changes
    return (
        report,
        load_fixture(FIXTURE),
        approve(report, change.id, "Approve the response envelope"),
    )


def test_generate_exact_reference_from_registered_test(
    reviewed: tuple[AnalysisReport, Fixture, Approval],
) -> None:
    report, fixture, decision = reviewed
    scope = authorize(report, fixture, decision)
    source = fixture.files[scope.path]
    repaired = rewrite(source, scope)
    diff = make_diff(source, repaired, scope.path)
    expected = REPO_ROOT / fixture.location / "patches/correct.patch"
    assert diff == expected.read_text()
    assert apply_diff(source, diff, scope.path) == repaired
    assert (REPO_ROOT / fixture.location / scope.path).read_bytes() == source


@pytest.mark.parametrize(
    "field",
    ["manifest_sha256", "old_spec_sha256", "new_spec_sha256", "change_set_id", "fixture_id"],
)
def test_stale_approval_does_not_authorize(
    reviewed: tuple[AnalysisReport, Fixture, Approval],
    field: str,
) -> None:
    report, fixture, decision = reviewed
    with pytest.raises(Refusal) as failure:
        authorize(report, fixture, decision.model_copy(update={field: "0" * 64}))
    assert failure.value.code == "stale_approval"


def test_unapproved_or_unknown_change_does_not_authorize(
    reviewed: tuple[AnalysisReport, Fixture, Approval],
) -> None:
    report, _, _ = reviewed
    assert outcomes(verify(FIXTURE, None))["authorization"] == ("fail", "approval_required")
    with pytest.raises(Refusal, match="eligible change"):
        approve(report, "unknown", "Unrecognized change")


@pytest.mark.parametrize(
    ("header", "code"),
    [
        ("b/../service.py", "patch_scope"),
        ("/tmp/test_transactions.py", "patch_scope"),
        ("b/oracle/intent.json", "patch_scope"),
        ("b/tests/conftest.py", "patch_scope"),
        ("b/tests/../../tests/test_transactions.py", "patch_scope"),
    ],
)
def test_patch_path_has_exact_allowlist(header: str, code: str) -> None:
    fixture = load_fixture(FIXTURE)
    raw = (REPO_ROOT / fixture.location / "patches/correct.patch").read_text()
    diff = raw.replace(f"+++ b/{PATCH_PATH}", f"+++ {header}")
    with pytest.raises(Refusal) as failure:
        apply_diff(fixture.files[PATCH_PATH], diff, PATCH_PATH)
    assert failure.value.code == code


@pytest.mark.parametrize("kind", ["extra_file", "stale_context", "oversize", "binary", "empty"])
def test_patch_parser_rejects_unsupported_hunks(kind: str) -> None:
    fixture = load_fixture(FIXTURE)
    raw = (REPO_ROOT / fixture.location / "patches/correct.patch").read_text()
    patch = {
        "extra_file": raw + raw,
        "stale_context": raw.replace("status_code == 200", "status_code == 204"),
        "oversize": raw + " " * 4096,
        "binary": raw.replace("return", "\x00") + "\x00",
        "empty": "",
    }[kind]
    with pytest.raises(Refusal):
        apply_diff(fixture.files[PATCH_PATH], patch, PATCH_PATH)


@pytest.mark.parametrize(
    "edit", ["skip", "pass_early", "assert_true", "weak_reference", "nonminimal"]
)
def test_unapproved_edits_are_rejected_without_candidate_execution(
    reviewed: tuple[AnalysisReport, Fixture, Approval],
    edit: str,
) -> None:
    report, fixture, decision = reviewed
    scope = authorize(report, fixture, decision)
    original = fixture.files[PATCH_PATH]
    allowed = rewrite(original, scope)
    if edit == "weak_reference":
        diff = (REPO_ROOT / fixture.location / "patches/weak.patch").read_text()
    elif edit == "nonminimal":
        diff = make_diff(original, allowed, PATCH_PATH)
        context_line = "     assert response.status_code == 200\n"
        diff = diff.replace(context_line, "-" + context_line[1:] + "+" + context_line[1:])
        assert apply_diff(original, diff, PATCH_PATH) == allowed
    else:
        replacement = {
            "skip": b'    __import__("pytest").skip("bypass")',
            "pass_early": b"    return",
            "assert_true": b"    assert True",
        }[edit]
        changed = allowed.replace(b"    assert response.status_code == 200", replacement)
        diff = make_diff(original, changed, PATCH_PATH)
    result = verify(FIXTURE, decision, patch=diff)
    assert result.disposition == "rejected"
    assert outcomes(result)["structure"] == ("fail", "unapproved_test_edit")
    assert result.runner_image is None
    assert result.targeted is None

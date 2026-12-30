"""Authorize and apply the one supported response-envelope rewrite."""

import ast
import json
import re
from dataclasses import dataclass
from difflib import unified_diff
from typing import Literal

from contractguard.models import AnalysisReport
from contractguard.registry import Fixture
from contractguard.verification.models import Approval

POLICY_VERSION = "envelope-1"
PATCH_PATH = "tests/test_transactions.py"
TARGET = f"{PATCH_PATH}::test_lists_transactions"
INVENTORY = {TARGET, "tests/test_health.py::test_health"}
MAX_PATCH_BYTES = 4096
MAX_PATCH_LINES = 40
HUNK = re.compile(r"@@ -(\d{1,5})(?:,(\d{1,5}))? \+(\d{1,5})(?:,(\d{1,5}))? @@\n")


class Refusal(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Scope:
    change_id: str
    path: str
    target: str
    method: str
    route: str
    field: str


@dataclass(frozen=True)
class ProposalContext:
    run_id: str
    scope: Scope
    manifest_sha256: str
    test_source: bytes
    observed_failure: Literal["expected_list_got_envelope"]


def approve(report: AnalysisReport, change_id: str, reason: str) -> Approval:
    change_set = report.changes
    if (
        report.disposition != "awaiting_change_approval"
        or not report.manifest_sha256
        or change_set is None
        or change_id not in {change.id for change in change_set.changes}
    ):
        raise Refusal("change_not_eligible", "Select an eligible change from a successful analysis")
    if not reason.strip():
        raise Refusal("approval_reason_missing", "A change approval requires a reason")
    return Approval(
        fixture_id=report.fixture_id,
        manifest_sha256=report.manifest_sha256,
        old_spec_sha256=change_set.old_spec.raw_sha256,
        new_spec_sha256=change_set.new_spec.raw_sha256,
        change_set_id=change_set.id,
        change_id=change_id,
        reason=reason,
    )


def authorize(report: AnalysisReport, fixture: Fixture, approval: Approval | None) -> Scope:
    if approval is None:
        raise Refusal("approval_required", "An explicit contract-change approval is required")
    if (
        fixture.manifest_sha256 != report.manifest_sha256
        or fixture.manifest.sha256 != report.input_sha256
    ):
        raise Refusal("analysis_input_drift", "Registered inputs changed after analysis")
    bound = approve(report, approval.change_id, approval.reason)
    if bound != approval:
        raise Refusal("stale_approval", "Approval does not match the current inputs and change set")
    assert report.changes is not None
    if len(report.changes.changes) != 1 or report.impact is None:
        raise Refusal("unsupported_repair_scope", "M2 requires a single mapped change")
    change = report.changes.changes[0]
    matches = [
        item
        for item in report.impact.mappings
        if item.change_id == change.id and item.observed_v2_failure and item.confidence == "direct"
    ]
    if (
        report.fixture_id != "transaction_envelope"
        or fixture.manifest.updated_variant != "v2"
        or set(fixture.manifest.expected_node_ids) != INVENTORY
        or change.category != "response_envelope"
        or change.operation is None
        or (change.operation.method, change.operation.path, change.envelope_field)
        != ("GET", "/transactions", "items")
        or len(matches) != 1
        or (matches[0].relative_path, matches[0].node_id) != (PATCH_PATH, TARGET)
        or PATCH_PATH not in fixture.manifest.execution_files
    ):
        raise Refusal("unsupported_repair_scope", "No deterministic rule matches this scope")
    return Scope(change.id, PATCH_PATH, TARGET, "get", "/transactions", "items")


def target_test(source: bytes, scope: Scope) -> ast.FunctionDef:
    try:
        # AST locations are UTF-8 byte offsets.
        tree = ast.parse(source.decode("utf-8"))
    except (SyntaxError, UnicodeError) as exc:
        raise Refusal(
            "unsupported_test_source", "The pinned test is not valid UTF-8 Python"
        ) from exc
    _, _, test_name = scope.target.partition("::")
    matching = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == test_name
    ]
    if len(matching) != 1:
        raise Refusal("rewrite_ambiguous", "Expected one supported test definition")
    return matching[0]


def rewrite(source: bytes, scope: Scope) -> bytes:
    body = target_test(source, scope).body
    request = ast.parse(f"response = client.{scope.method}({json.dumps(scope.route)})").body[0]
    access = ast.parse("transactions = response.json()").body[0]
    if (
        len(body) < 3
        or ast.dump(body[0]) != ast.dump(request)
        or ast.dump(body[2]) != ast.dump(access)
    ):
        raise Refusal("rewrite_ambiguous", "Expected a unique supported JSON accessor")
    lines = source.splitlines(keepends=True)
    statement = body[2]
    if statement.end_lineno != statement.lineno or statement.end_col_offset is None:
        raise Refusal("rewrite_ambiguous", "Expected a single-line JSON accessor")
    line = lines[statement.lineno - 1]
    index = statement.end_col_offset
    lines[statement.lineno - 1] = (
        line[:index] + f"[{json.dumps(scope.field)}]".encode() + line[index:]
    )
    return b"".join(lines)


def make_diff(source: bytes, updated: bytes, path: str) -> str:
    return "".join(
        unified_diff(
            source.decode().splitlines(keepends=True),
            updated.decode().splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
        )
    )


def make_edit_diff(context: ProposalContext, original: bytes, replacement: bytes) -> str:
    """Compile one exact LF-terminated source line without choosing its replacement."""
    source, scope = context.test_source, context.scope
    lines = source.splitlines(keepends=True)
    matches = [index for index, line in enumerate(lines) if line == original + b"\n"]
    if not matches:
        raise Refusal("edit_original_missing", "The original line is absent from the pinned test")
    if len(matches) != 1:
        raise Refusal("edit_original_ambiguous", "The original line occurs more than once")
    (index,) = matches
    target = target_test(source, scope)
    if target.end_lineno is None or not target.lineno < index + 1 <= target.end_lineno:
        raise Refusal("edit_out_of_scope", "The matched line is outside the authorized test")
    if original == replacement:
        raise Refusal("edit_no_change", "The proposed edit leaves the line unchanged")
    lines[index] = replacement + b"\n"
    diff = make_diff(source, b"".join(lines), scope.path)
    if len(diff.encode()) > MAX_PATCH_BYTES or len(diff.splitlines()) > MAX_PATCH_LINES:
        raise Refusal("edit_diff_limit", "The generated patch exceeds the patch limits")
    return diff


def apply_diff(source: bytes, diff: str, path: str) -> bytes:
    """Parse one bounded, exact-context text hunk for the already authorized file."""
    try:
        encoded = diff.encode("utf-8")
    except UnicodeError as exc:
        raise Refusal("patch_format", "Expected a UTF-8 text patch") from exc
    if len(encoded) > MAX_PATCH_BYTES or "\x00" in diff or "\r" in diff or not diff.endswith("\n"):
        raise Refusal("patch_format", "Patch exceeds limits or contains unsupported text")
    lines = diff.splitlines(keepends=True)
    if len(lines) > MAX_PATCH_LINES or len(lines) < 4:
        raise Refusal("patch_format", "Patch must contain one bounded text hunk")
    if lines[:2] != [f"--- a/{path}\n", f"+++ b/{path}\n"]:
        raise Refusal("patch_scope", "Patch headers must name the exact authorized test file")
    header = HUNK.fullmatch(lines[2])
    if header is None:
        raise Refusal("patch_format", "Invalid unified-diff hunk header")
    old_start, old_count, new_start, new_count = (int(value or "1") for value in header.groups())
    old_lines, new_lines = [], []
    for line in lines[3:]:
        marker, text = line[0], line[1:]
        if marker not in " +-":
            raise Refusal("patch_format", "Only one unified-diff text hunk is supported")
        if marker in " -":
            old_lines.append(text.encode())
        if marker in " +":
            new_lines.append(text.encode())
    if not (
        old_start == new_start > 0 and old_count == len(old_lines) and new_count == len(new_lines)
    ):
        raise Refusal("patch_format", "Hunk ranges and line counts disagree")
    original = source.splitlines(keepends=True)
    start = old_start - 1
    if old_count == 0 or original[start : start + old_count] != old_lines:
        raise Refusal("patch_context", "Hunk context does not match the pinned original")
    return b"".join(original[:start] + new_lines + original[start + old_count :])

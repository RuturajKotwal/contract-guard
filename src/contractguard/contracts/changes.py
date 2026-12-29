"""Map upstream findings to a conservative, typed OpenAPI change vocabulary."""

import re
from dataclasses import dataclass
from urllib.parse import unquote

from pydantic import JsonValue

from contractguard.contracts.oasdiff import DiffEvidence, Finding
from contractguard.contracts.specs import METHODS, JSONObject, Spec, lookup, pointer
from contractguard.models import Category, Change, ChangeSet, Operation
from contractguard.registry import PathRename, hash_bytes, json_bytes

ARRAY_ANNOTATIONS = {"title", "description", "examples", "example", "$comment"}
REMOVAL_RULES = {"api-path-removed", "api-path-removed-without-deprecation"}
REQUIRED_RULES = {"request-property-became-required", "new-required-request-property"}


@dataclass(frozen=True)
class Details:
    category: Category
    operation: Operation
    rationale: str
    old_pointer: str | None
    new_pointer: str | None
    before: JsonValue
    after: JsonValue
    new_operation: Operation | None = None
    envelope_field: str | None = None


def member(value: JsonValue, *keys: str) -> JsonValue:
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def resolve(document: JSONObject, value: JsonValue) -> JsonValue:
    seen: set[str] = set()
    while isinstance(value, dict) and "$ref" in value:
        ref = value["$ref"]
        if len(value) != 1 or not isinstance(ref, str) or ref in seen:
            return None
        seen.add(ref)
        value = lookup(document, unquote(ref[1:]))
    return value


def same_schema(old: Spec, new: Spec, before: JsonValue, after: JsonValue) -> bool:
    # Compare identical trees along with the contents of all of their referenced components.
    if before is None or before != after:
        return False
    checked: set[str] = set()
    pending: list[JsonValue] = [before]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            ref = value.get("$ref")
            if isinstance(ref, str) and ref not in checked:
                checked.add(ref)
                before_target = lookup(old.document, unquote(ref[1:]))
                try:
                    after_target = lookup(new.document, unquote(ref[1:]))
                except (KeyError, IndexError):
                    return False
                if before_target != after_target:
                    return False
                pending.append(before_target)
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
    return True


def envelope(finding: Finding, operation: Operation, old: Spec, new: Spec) -> Details | None:
    status = re.search(r"for status `([1-5][0-9]{2})`$", finding.text)
    if status is None:
        return None
    parts = (
        "paths",
        operation.path,
        operation.method.lower(),
        "responses",
        status[1],
        "content",
        "application/json",
        "schema",
    )
    before = resolve(old.document, member(old.document, *parts))
    after = resolve(new.document, member(new.document, *parts))
    if (
        not isinstance(before, dict)
        or before.get("type") != "array"
        or not isinstance(after, dict)
        or after.get("type") != "object"
        or after.keys() - (ARRAY_ANNOTATIONS | {"type", "properties", "required"})
    ):
        return None
    properties = after.get("properties")
    required = after.get("required")
    if (
        not isinstance(properties, dict)
        or not isinstance(required, list)
        or any(not isinstance(field, str) or field not in properties for field in required)
    ):
        return None
    # Compare the complete array constraints and the transitive item schemas.
    old_array = {key: value for key, value in before.items() if key not in ARRAY_ANNOTATIONS}
    fields = []
    for field in sorted(properties.keys()):
        value = resolve(new.document, properties[field])
        if isinstance(value, dict) and field in required:
            new_array = {key: item for key, item in value.items() if key not in ARRAY_ANNOTATIONS}
            if same_schema(old, new, old_array, new_array):
                fields.append(field)
    if len(fields) != 1:
        return None
    return Details(
        "response_envelope",
        operation,
        "A required object field preserves the original array schema",
        pointer(*parts),
        pointer(*parts),
        before,
        after,
        envelope_field=fields[0],
    )


def rename(
    operation: Operation, old: Spec, new: Spec, declarations: list[PathRename]
) -> Details | None:
    declaration = next(
        (
            item
            for item in declarations
            if item.method == operation.method and item.old_path == operation.path
        ),
        None,
    )
    if declaration is None:
        return None
    before_parts = ("paths", operation.path, operation.method.lower())
    after_parts = ("paths", declaration.new_path, operation.method.lower())
    before = member(old.document, *before_parts)
    after = member(new.document, *after_parts)
    if (
        member(new.document, *before_parts) is not None
        or member(old.document, *after_parts) is not None
        or not isinstance(before, dict)
        or not same_schema(old, new, before, after)
    ):
        return None
    # Path-item settings are inherited by the operation.
    for field in ("parameters", "servers"):
        previous = member(old.document, "paths", operation.path, field)
        current = member(new.document, "paths", declaration.new_path, field)
        if previous is not None or current is not None:
            if not same_schema(old, new, previous, current):
                return None
    return Details(
        "endpoint_path_rename",
        operation,
        "The fixture declares this move and the operation is unchanged",
        pointer(*before_parts),
        pointer(*after_parts),
        operation.path,
        declaration.new_path,
        new_operation=Operation(method=operation.method, path=declaration.new_path),
    )


def required_field(finding: Finding, operation: Operation, old: Spec, new: Spec) -> Details | None:
    parts = (
        "paths",
        operation.path,
        operation.method.lower(),
        "requestBody",
        "content",
        "application/json",
        "schema",
    )
    source_before = member(old.document, *parts)
    source_after = member(new.document, *parts)
    before = resolve(old.document, source_before)
    after = resolve(new.document, source_after)
    if not isinstance(before, dict) or not isinstance(after, dict):
        return None
    if before.get("type") != "object" or after.get("type") != "object":
        return None
    earlier, later = before.get("required", []), after.get("required", [])
    properties = after.get("properties")
    if (
        not isinstance(earlier, list)
        or not isinstance(later, list)
        or not isinstance(properties, dict)
    ):
        return None
    if not all(isinstance(field, str) for field in [*earlier, *later]):
        return None
    added = [name for name in later if isinstance(name, str) and name not in earlier]
    matching = [name for name in added if name in properties and f"`{name}`" in finding.text]
    if len(matching) != 1:
        return None
    field = matching[0]
    # Require an exact top-level finding and corroborate it with the schemas.
    if finding.id == "request-property-became-required":
        if (
            finding.text != f"the request property `{field}` became required"
            or member(before, "properties", field) is None
        ):
            return None
    elif (
        finding.text != f"added the new required request property `{field}`"
        or member(before, "properties", field) is not None
    ):
        return None
    old_property = member(before, "properties", field)
    new_property = properties[field]
    return Details(
        "required_request_field",
        operation,
        "A top-level JSON request field became mandatory",
        pointer(*parts) if old_property is not None else None,
        pointer(*parts),
        {"field": field, "required": False, "schema": old_property},
        {"field": field, "required": True, "schema": new_property},
    )


def describe(
    finding: Finding,
    operation: Operation | None,
    old: Spec,
    new: Spec,
    declarations: list[PathRename],
) -> Details | None:
    if operation is None:
        return None
    if finding.id == "response-body-type-changed":
        return envelope(finding, operation, old, new)
    if finding.id in REMOVAL_RULES:
        return rename(operation, old, new, declarations)
    if finding.id in REQUIRED_RULES:
        return required_field(finding, operation, old, new)
    return None


def normalize_changes(
    evidence: DiffEvidence, old: Spec, new: Spec, declarations: list[PathRename]
) -> ChangeSet:
    records: dict[str, Change] = {}
    for finding in evidence.findings:
        operation = (
            Operation(method=finding.operation.upper(), path=finding.path)
            if finding.operation.lower() in METHODS and finding.path.startswith("/")
            else None
        )
        details = describe(finding, operation, old, new, declarations)
        change = Change(
            id="",
            category=details.category if details else "unsupported",
            severity="breaking" if finding.level == 3 else "warning",
            operation=operation,
            new_operation=details.new_operation if details else None,
            old_pointer=details.old_pointer if details else None,
            new_pointer=details.new_pointer if details else None,
            before=details.before if details else None,
            after=details.after if details else None,
            envelope_field=details.envelope_field if details else None,
            engine_rule=finding.id,
            reported_path=finding.path or None,
            reported_method=finding.operation or None,
            rationale=details.rationale if details else finding.text,
        )
        stable = change.model_dump(
            mode="json",
            exclude={
                "id",
                "rationale",
                "engine_rule",
                "severity",
                "reported_path",
                "reported_method",
            },
        )
        if details is None:
            stable["engine_rule"] = finding.id
            stable["engine_text"] = finding.text
            stable["reported_path"] = finding.path
            stable["reported_method"] = finding.operation
        change.id = "cg_" + hash_bytes(json_bytes(stable))
        records[change.id] = change
    set_id = hash_bytes(
        json_bytes(
            [
                evidence.engine,
                evidence.version,
                old.identity.normalized_sha256,
                new.identity.normalized_sha256,
                sorted(records),
            ]
        )
    )
    return ChangeSet(
        id="changes_" + set_id,
        old_spec=old.identity,
        new_spec=new.identity,
        engine=evidence.engine,
        engine_version=evidence.version,
        duration_seconds=evidence.duration_seconds,
        changes=[records[key] for key in sorted(records)],
        validation_warnings=evidence.warnings,
    )

import json

import pytest
import yaml

from contractguard.contracts.changes import normalize_changes
from contractguard.contracts.oasdiff import Oasdiff
from contractguard.contracts.specs import load_spec, lookup
from contractguard.errors import AnalysisError
from contractguard.registry import PathRename


def intake(path: str, field: str | None = None) -> bytes:
    shape: dict[str, object] = {"type": "object", "properties": {"label": {"type": "string"}}}
    if field is not None:
        shape["required"] = [field]
        shape["properties"] = {"label": {"type": "string"}, field: {"type": "string"}}
    return json.dumps(
        {
            "openapi": "3.1.0",
            "info": {"title": "Dispatch Intake", "version": "1"},
            "paths": {
                path: {
                    "post": {
                        "operationId": "submit",
                        "responses": {"204": {"description": "Submitted"}},
                        "requestBody": {
                            "required": True,
                            "content": {"application/json": {"schema": shape}},
                        },
                    }
                }
            },
        }
    ).encode()


def test_oasdiff_yaml_json_normalize_equivalently() -> None:
    raw = intake("/dispatches")
    old = load_spec("old.json", raw)
    new = load_spec("new.yaml", yaml.safe_dump(json.loads(raw), sort_keys=False).encode())
    assert old.identity.raw_sha256 != new.identity.raw_sha256
    assert old.identity.normalized_sha256 == new.identity.normalized_sha256
    assert Oasdiff().compare(old, new).findings == []


def test_path_rename_requires_a_declaration_and_matching_operation() -> None:
    old = load_spec("old.json", intake("/dispatches"))
    new = load_spec("new.json", intake("/submissions"))
    evidence = Oasdiff().compare(old, new)
    changes = normalize_changes(evidence, old, new, [])
    assert [change.category for change in changes.changes] == ["unsupported"]
    declaration = PathRename(method="POST", old_path="/dispatches", new_path="/submissions")
    (renamed,) = normalize_changes(evidence, old, new, [declaration]).changes
    assert renamed.category == "endpoint_path_rename"
    assert (renamed.before, renamed.after) == ("/dispatches", "/submissions")
    assert renamed.old_pointer == "/paths/~1dispatches/post"
    assert renamed.new_pointer == "/paths/~1submissions/post"
    assert lookup(old.document, renamed.old_pointer) == lookup(new.document, renamed.new_pointer)


@pytest.mark.parametrize("field", ["label", "warehouse"])
def test_required_request_field_matches_real_engine_finding(field: str) -> None:
    old = load_spec("old.json", intake("/dispatches"))
    new = load_spec("new.json", intake("/dispatches", field))
    result = normalize_changes(Oasdiff().compare(old, new), old, new, [])
    (change,) = result.changes
    assert change.category == "required_request_field"
    assert change.before == {
        "field": field,
        "required": False,
        "schema": {"type": "string"} if field == "label" else None,
    }
    assert change.after == {"field": field, "required": True, "schema": {"type": "string"}}
    assert change.new_pointer is not None
    target = lookup(new.document, change.new_pointer)
    assert isinstance(target, dict) and target["required"] == [field]


def test_oasdiff_validation_rejects_bad_schema_type() -> None:
    raw = intake("/dispatches")
    old = load_spec("old.json", raw)
    bad = load_spec("new.json", raw.replace(b'"string"', b'"int"'))
    with pytest.raises(AnalysisError) as caught:
        Oasdiff().compare(old, bad)
    assert caught.value.disposition == "invalid_input"
    assert "schema-type-unsupported" in caught.value.issue.message

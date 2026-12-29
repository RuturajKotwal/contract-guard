import json
from pathlib import Path

import pytest

from contractguard.contracts.specs import load_spec
from contractguard.errors import AnalysisError
from contractguard.registry import REPO_ROOT, load_fixture, read_registered_file

FIXTURE = "transaction_envelope"


def test_registration_pins_fixture_hashes() -> None:
    fixture = load_fixture(FIXTURE)
    assert len(fixture.manifest_sha256) == 64
    assert (
        fixture.files["specs/v1.json"]
        == (REPO_ROOT / fixture.location / "specs/v1.json").read_bytes()
    )
    assert "oracle/intent.json" not in fixture.manifest.execution_files


@pytest.mark.parametrize(
    "relative", ["../outside.json", "/tmp/file.json", "sub//file.json", "a\\b"]
)
def test_registered_paths_reject_escapes(tmp_path: Path, relative: str) -> None:
    with pytest.raises(AnalysisError) as caught:
        read_registered_file(tmp_path, relative)
    assert caught.value.issue.code == "unsafe_fixture_path"


def test_registered_paths_reject_symlink_parents(tmp_path: Path) -> None:
    (tmp_path / "linked").symlink_to(REPO_ROOT)
    with pytest.raises(AnalysisError) as caught:
        read_registered_file(tmp_path, "linked/PROJECT.md")
    assert caught.value.issue.code == "unreadable_fixture_file"


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("v1.json", b"{", "invalid_spec"),
        ("v1.json", b'{"a":1,"a":2}', "invalid_spec"),
        ("v1.json", b'{"field":NaN}', "invalid_spec"),
        ("v1.yaml", b"key: a\nkey: b", "invalid_spec"),
        ("v1.yaml", b"? [a, b]\n: value", "invalid_spec"),
        ("v1.yaml", b"x: &ref test\ny: *ref", "yaml_alias_or_anchor"),
        ("v1.yaml", b"x: !!python/object:builtins.object {}", "invalid_spec"),
        ("v1.json", b'{"openapi":"3.0.3"}', "unsupported_openapi_version"),
        ("v1.txt", b"{}", "unsupported_spec_format"),
        ("v1.json", b" " * (256 * 1024 + 1), "input_size_limit"),
        ("v1.json", b'{"a":' + b"[" * 70 + b"0" + b"]" * 70 + b"}", "spec_complexity_limit"),
    ],
)
def test_spec_parse_and_scope(name: str, data: bytes, code: str) -> None:
    with pytest.raises(AnalysisError) as caught:
        load_spec(name, data)
    assert caught.value.issue.code == code


@pytest.mark.parametrize(
    ("ref", "code"),
    [
        ("https://example.invalid/openapi.json", "external_or_unsupported_reference"),
        ("other.yaml#/components/schemas/A", "external_or_unsupported_reference"),
        ("file:///tmp/other.json", "external_or_unsupported_reference"),
        ("#/components/schemas/Missing", "invalid_spec"),
    ],
)
def test_references_are_local_and_must_resolve(ref: str, code: str) -> None:
    spec = {
        "openapi": "3.1.0",
        "info": {"title": "Sample", "version": "1"},
        "paths": {},
        "components": {"schemas": {"A": {"$ref": ref}}},
    }
    with pytest.raises(AnalysisError) as caught:
        load_spec("v2.json", json.dumps(spec).encode())
    assert caught.value.issue.code == code


def test_invalid_response_status_key_is_rejected_before_oasdiff() -> None:
    spec = {
        "openapi": "3.1.0",
        "info": {"title": "Sample", "version": "1"},
        "paths": {"/items": {"get": {"responses": {"SUCCESS": {"description": "OK"}}}}},
    }
    with pytest.raises(AnalysisError, match="Invalid response status code"):
        load_spec("new.json", json.dumps(spec).encode())

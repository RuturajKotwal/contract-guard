"""Normalize a bounded, local OpenAPI 3.1 subset before invoking tools."""

import json
import math
import re
from collections.abc import Hashable
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import unquote

import yaml
from pydantic import JsonValue
from yaml.events import AliasEvent
from yaml.nodes import MappingNode

from contractguard.errors import AnalysisError
from contractguard.models import SpecIdentity
from contractguard.registry import MAX_INPUT_BYTES, hash_bytes, json_bytes, unique_object

type JSONObject = dict[str, JsonValue]
MAX_DEPTH = 64
MAX_NODES = 30_000
UNSUPPORTED_KEYWORDS = {
    "$id",
    "$schema",
    "$anchor",
    "$dynamicRef",
    "$dynamicAnchor",
    "$recursiveRef",
    "$recursiveAnchor",
    "jsonSchemaDialect",
    "operationRef",
    "discriminator",
    "externalValue",
}
METHODS = frozenset({"get", "put", "post", "delete", "options", "head", "patch", "trace"})
PATH_FIELDS = {"summary", "description", "servers", "parameters"} | METHODS
RESPONSE_CODE = re.compile(r"default|[1-5](?:[0-9]{2}|XX)")


@dataclass(frozen=True)
class Spec:
    identity: SpecIdentity
    document: JSONObject
    contents: bytes


class LocalYAMLLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[Hashable, object]:
        pairs = []
        for key, value in self.construct_pairs(node, deep=deep):
            if not isinstance(key, str):
                raise ValueError("Expected string object keys")
            pairs.append((key, value))
        return {key: value for key, value in unique_object(pairs).items()}


def parse_yaml(text: str) -> object:
    for event in yaml.parse(text, Loader=LocalYAMLLoader):
        if isinstance(event, AliasEvent) or getattr(event, "anchor", None) is not None:
            raise AnalysisError(
                "unsupported_input",
                "yaml_alias_or_anchor",
                "YAML anchors and aliases are unsupported",
            )
    return yaml.load(text, Loader=LocalYAMLLoader)


def pointer(*parts: str) -> str:
    return "".join("/" + part.replace("~", "~0").replace("/", "~1") for part in parts)


def lookup(value: JsonValue, location: str) -> JsonValue:
    if not location.startswith("/"):
        raise KeyError(location)
    for encoded in location[1:].split("/"):
        if re.search(r"~(?![01])", encoded):
            raise KeyError(location)
        part = encoded.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict):
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]{0,5}", part):
            value = value[int(part)]
        else:
            raise KeyError(location)
    return value


def checked_json_tree(raw: object) -> JSONObject:
    if not isinstance(raw, dict):
        raise ValueError("Expected an object")
    pending: list[tuple[object, int]] = [(raw, 0)]
    visited = 0
    while pending:
        value, depth = pending.pop()
        visited += 1
        if depth > MAX_DEPTH or visited > MAX_NODES:
            raise AnalysisError("unsupported_input", "spec_complexity_limit", "Spec is too complex")
        if isinstance(value, dict):
            for key, child in value.items():
                if not isinstance(key, str):
                    raise ValueError("Expected string object keys")
                if key in UNSUPPORTED_KEYWORDS:
                    raise AnalysisError(
                        "unsupported_input",
                        "unsupported_spec_keyword",
                        f"OpenAPI keyword {key} is unsupported",
                    )
                pending.append((child, depth + 1))
        elif isinstance(value, list):
            pending.extend((child, depth + 1) for child in value)
        elif not (
            value is None
            or isinstance(value, (str, bool, int))
            or isinstance(value, float)
            and math.isfinite(value)
        ):
            raise ValueError("Expected JSON-compatible values")
    return raw


def check_references(document: JSONObject) -> None:
    pending: list[JsonValue] = [document]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            if "$ref" in value:
                ref = value["$ref"]
                if not isinstance(ref, str):
                    raise ValueError("Invalid reference value")
                if not ref.startswith("#/"):
                    raise AnalysisError(
                        "unsupported_input",
                        "external_or_unsupported_reference",
                        "Only same-document JSON Pointer references are supported",
                    )
                target = lookup(document, unquote(ref[1:], errors="strict"))
                if not isinstance(target, (dict, bool)):
                    raise ValueError("Reference does not name a schema or OpenAPI object")
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)


def check_operations(paths: JSONObject) -> None:
    for path, item in paths.items():
        if path.startswith("x-"):
            continue
        if not path.startswith("/") or not isinstance(item, dict):
            raise ValueError("Invalid path item")
        if "$ref" in item:
            raise AnalysisError(
                "unsupported_input",
                "unsupported_path_item",
                "Referenced path items are unsupported",
            )
        for key, definition in item.items():
            if key not in PATH_FIELDS and not key.startswith("x-"):
                raise ValueError("Unknown path item field")
            if key not in METHODS:
                continue
            if not isinstance(definition, dict):
                raise ValueError("Invalid HTTP operation object")
            if definition.get("callbacks"):
                raise AnalysisError(
                    "unsupported_input",
                    "unsupported_callbacks",
                    "Callback operations are unsupported",
                )
            responses = definition.get("responses")
            if responses is None:
                raise AnalysisError(
                    "unsupported_input",
                    "missing_response_contract",
                    "Operation has no response contract",
                )
            if not isinstance(responses, dict) or not responses:
                raise ValueError("Expected a nonempty response object")
            declared = {
                code: response for code, response in responses.items() if not code.startswith("x-")
            }
            if not declared or any(
                not RESPONSE_CODE.fullmatch(code) or not isinstance(response, dict)
                for code, response in declared.items()
            ):
                raise ValueError("Invalid response status code or response object")


def load_spec(path: str, data: bytes) -> Spec:
    suffix = PurePosixPath(path).suffix.lower()
    if suffix not in {".json", ".yaml", ".yml"}:
        raise AnalysisError(
            "unsupported_input", "unsupported_spec_format", f"Unsupported format for {path}"
        )
    if len(data) > MAX_INPUT_BYTES:
        raise AnalysisError("unsupported_input", "input_size_limit", f"{path} exceeds 256 KiB")
    try:
        text = data.decode("utf-8")
        raw = (
            json.loads(text, object_pairs_hook=unique_object)
            if suffix == ".json"
            else parse_yaml(text)
        )
        document = checked_json_tree(raw)
        version = document.get("openapi")
        if not isinstance(version, str):
            raise ValueError("Missing or invalid OpenAPI version")
        if version != "3.1.0":
            raise AnalysisError(
                "unsupported_input",
                "unsupported_openapi_version",
                "Only OpenAPI 3.1.0 is supported",
            )
        info = document.get("info")
        paths = document.get("paths")
        if (
            not isinstance(info, dict)
            or any(
                not isinstance(info.get(key), str) or not info[key] for key in ("title", "version")
            )
            or not isinstance(paths, dict)
        ):
            raise ValueError("OpenAPI info and paths are required")
        check_references(document)
        if document.get("webhooks"):
            raise AnalysisError(
                "unsupported_input", "unsupported_webhooks", "Webhooks are unsupported"
            )
        check_operations(paths)
        contents = json_bytes(document)
        # Reject unpaired Unicode escapes before passing the normalized spec to Go.
        json.dumps(document, ensure_ascii=False).encode("utf-8")
    except RecursionError as exc:
        raise AnalysisError(
            "unsupported_input", "spec_complexity_limit", f"{path} exceeds parser nesting limits"
        ) from exc
    except (KeyError, IndexError) as exc:
        raise AnalysisError(
            "invalid_input", "invalid_spec", f"{path} has an unresolved pointer"
        ) from exc
    except (UnicodeError, yaml.YAMLError) as exc:
        raise AnalysisError(
            "invalid_input", "invalid_spec", f"{path} has invalid UTF-8 or YAML"
        ) from exc
    except ValueError as exc:
        raise AnalysisError("invalid_input", "invalid_spec", f"{path}: {exc}") from exc
    return Spec(
        SpecIdentity(
            path=path,
            raw_sha256=hash_bytes(data),
            normalized_sha256=hash_bytes(contents),
            openapi=version,
        ),
        document,
        contents,
    )

"""Load approved fixture versions as bounded byte snapshots."""

import errno
import hashlib
import json
import os
import re
import stat
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Annotated, BinaryIO, Literal

from pydantic import Field, ValidationError

from contractguard.errors import AnalysisError
from contractguard.models import EvidenceModel

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY = {"transaction_envelope": "fixtures/transaction_envelope"}
MAX_INPUT_BYTES = 256 * 1024
MAX_PINNED_FILES = 32
type Variant = Literal["v1", "v2"]
type Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class PathRename(EvidenceModel):
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE"]
    old_path: str
    new_path: str


class FixtureManifest(EvidenceModel):
    schema_version: Literal[1]
    fixture_id: str
    old_spec: str
    new_spec: str
    baseline_variant: Variant
    updated_variant: Variant
    execution_files: list[str]
    oracle: str
    expected_node_ids: list[str]
    path_renames: list[PathRename] = Field(default_factory=list)
    sha256: dict[str, Sha256]


@dataclass(frozen=True)
class Fixture:
    location: str
    manifest: FixtureManifest
    manifest_sha256: str
    files: dict[str, bytes]


def hash_bytes(contents: bytes) -> str:
    return hashlib.sha256(contents).hexdigest()


def json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique_object(items: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate object key")
        result[key] = value
    return result


def safe_parts(relative: str) -> tuple[str, ...]:
    path = PurePosixPath(relative)
    if (
        not re.fullmatch(r"[a-zA-Z0-9_./-]+", relative)
        or path.is_absolute()
        or not path.parts
        or ".." in path.parts
        or relative != path.as_posix()
    ):
        raise AnalysisError("invalid_input", "unsafe_fixture_path", "Unsafe relative fixture path")
    return path.parts


def read_registered_file(root: Path, relative: str) -> bytes:
    *directories, filename = safe_parts(relative)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        with ExitStack() as stack:
            parent = os.open(root, flags)
            stack.callback(os.close, parent)
            for directory in directories:
                parent = os.open(directory, flags, dir_fd=parent)
                stack.callback(os.close, parent)
            descriptor = os.open(
                filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent
            )
            with os.fdopen(descriptor, "rb") as stream:
                return bounded_read(stream, relative)
    except FileNotFoundError as exc:
        raise AnalysisError("invalid_input", "missing_fixture_file", f"Missing {relative}") from exc
    except OSError as exc:
        if exc.errno not in {errno.ELOOP, errno.ENOTDIR}:
            raise AnalysisError(
                "infra_error", "fixture_file_io", f"Cannot read registered file {relative}"
            ) from exc
        raise AnalysisError(
            "invalid_input", "unreadable_fixture_file", f"Cannot safely open {relative}"
        ) from exc


def bounded_read(stream: BinaryIO, relative: str) -> bytes:
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        raise AnalysisError("invalid_input", "invalid_fixture_file", f"{relative} is not a file")
    data = stream.read(MAX_INPUT_BYTES + 1)
    if len(data) > MAX_INPUT_BYTES:
        raise AnalysisError("unsupported_input", "input_size_limit", f"{relative} exceeds 256 KiB")
    return data


def load_fixture(fixture_id: str, root: Path = REPO_ROOT) -> Fixture:
    location = REGISTRY.get(fixture_id)
    if location is None:
        raise AnalysisError("invalid_input", "unknown_fixture", "Fixture ID is not registered")

    raw = read_registered_file(root, f"{location}/manifest.json")
    try:
        value = json.loads(raw, object_pairs_hook=unique_object)
        manifest = FixtureManifest.model_validate(value)
    except (ValueError, ValidationError, RecursionError) as exc:
        raise AnalysisError(
            "invalid_input", "invalid_manifest", "Invalid fixture manifest"
        ) from exc

    executable = set(manifest.execution_files)
    protected = {manifest.old_spec, manifest.new_spec, manifest.oracle}
    expected = manifest.expected_node_ids
    paths = executable | protected
    rename_sources = {(item.method, item.old_path) for item in manifest.path_renames}
    rename_targets = {(item.method, item.new_path) for item in manifest.path_renames}
    if (
        manifest.fixture_id != fixture_id
        or len(paths) > MAX_PINNED_FILES
        or paths != manifest.sha256.keys()
        or not executable
        or executable & protected
        or manifest.oracle in (manifest.old_spec, manifest.new_spec)
        or len(executable) != len(manifest.execution_files)
        or any(not name.endswith(".py") for name in executable)
        or not expected
        or len(expected) != len(set(expected))
        or len(rename_sources) != len(manifest.path_renames)
        or len(rename_targets) != len(manifest.path_renames)
        or rename_sources & rename_targets
        or any(not route.startswith("/") for _, route in rename_sources | rename_targets)
        or any(
            "::" not in node
            or not node.startswith("tests/")
            or node.split("::")[0] not in executable
            for node in expected
        )
    ):
        raise AnalysisError(
            "invalid_input", "invalid_manifest", "Manifest identity, file roles or test pins differ"
        )
    if manifest.oracle.startswith("tests/"):
        raise AnalysisError("invalid_input", "invalid_manifest", "Oracle must be outside tests/")

    files = {}
    for relative in sorted(paths):
        safe_parts(relative)
        data = read_registered_file(root, f"{location}/{relative}")
        if hash_bytes(data) != manifest.sha256[relative]:
            raise AnalysisError(
                "invalid_input", "fixture_digest_mismatch", f"Digest differs for {relative}"
            )
        files[relative] = data
    return Fixture(location, manifest, hash_bytes(raw), files)

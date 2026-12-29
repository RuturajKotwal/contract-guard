"""Trace likely impact using pinned consumer sources and Pytest observations."""

import ast
import re
from collections import defaultdict
from typing import Literal
from urllib.parse import urlsplit

from contractguard.contracts.specs import METHODS
from contractguard.models import Change, ExecutionEvidence, ImpactMapping, ImpactReport, Operation
from contractguard.registry import Fixture

type Definition = ast.FunctionDef | ast.AsyncFunctionDef


def definitions(tree: ast.Module | ast.ClassDef, prefix: str = "") -> dict[str, Definition]:
    result = {}
    for statement in tree.body:
        if isinstance(statement, ast.ClassDef):
            result.update(definitions(statement, prefix + statement.name + "::"))
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result[prefix + statement.name] = statement
    return result


def direct_http_calls(function: Definition) -> list[tuple[Operation, int]]:
    if not any(
        argument.arg == "client"
        for argument in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]
    ):
        return []
    requests = []
    for node in ast.walk(function):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "client"
            and node.func.attr in METHODS
        ):
            continue
        argument = (
            node.args[0]
            if node.args
            else next((keyword.value for keyword in node.keywords if keyword.arg == "url"), None)
        )
        if not (
            isinstance(argument, ast.Constant)
            and isinstance(argument.value, str)
            and argument.value.startswith("/")
            and not argument.value.startswith("//")
        ):
            continue
        route = urlsplit(argument.value).path
        requests.append((Operation(method=node.func.attr.upper(), path=route), node.lineno))
    return requests


def match_route(call: Operation, operation: Operation) -> Literal["direct", "heuristic"] | None:
    if call.method != operation.method:
        return None
    if call.path == operation.path and "{" not in operation.path:
        return "direct"
    parts = re.split(r"(\{[^/{}]+\})", operation.path)
    if len(parts) > 1:
        pattern = "".join("[^/]+" if part.startswith("{") else re.escape(part) for part in parts)
        if re.fullmatch(pattern, call.path):
            return "heuristic"
    return None


def analyze_impact(
    fixture: Fixture, changes: list[Change], updated: ExecutionEvidence
) -> ImpactReport:
    sources = {}
    for name in fixture.manifest.execution_files:
        if name.startswith("tests/"):
            sources[name] = definitions(ast.parse(fixture.files[name], filename=name))

    mappings = []
    failures = {test.node_id for test in updated.tests if test.status == "failed"}
    by_failure: defaultdict[str, set[str]] = defaultdict(set)
    unique_direct_changes: set[str] = set()
    for test in updated.tests:
        relative, _, callable_id = test.node_id.partition("::")
        function_name = callable_id.split("[", 1)[0]
        function = sources.get(relative, {}).get(function_name)
        if function is None:
            continue
        calls = direct_http_calls(function)
        for change in changes:
            best: ImpactMapping | None = None
            for operation in (change.operation, change.new_operation):
                if operation is None:
                    continue
                for call, line in calls:
                    confidence = match_route(call, operation)
                    if confidence and (best is None or best.confidence == "heuristic"):
                        best = ImpactMapping(
                            change_id=change.id,
                            node_id=test.node_id,
                            relative_path=relative,
                            function=function_name,
                            confidence=confidence,
                            source_line=line,
                            matched_operation=operation,
                            observed_v2_failure=test.node_id in failures,
                            rationale=(
                                "Literal client call matches method and path"
                                if confidence == "direct"
                                else "Literal client call matches a parameterized route"
                            ),
                        )
            if best is not None:
                mappings.append(best)
                if best.observed_v2_failure and best.confidence == "direct":
                    by_failure[test.node_id].add(change.id)
    for links in by_failure.values():
        if len(links) == 1:
            unique_direct_changes.update(links)

    mapped_failures = {item.node_id for item in mappings if item.observed_v2_failure}
    mapped_changes = {item.change_id for item in mappings}
    return ImpactReport(
        mappings=mappings,
        unmapped_change_ids=sorted({change.id for change in changes} - mapped_changes),
        unmapped_failure_node_ids=sorted(failures - mapped_failures),
        uncertain_change_ids=sorted({change.id for change in changes} - unique_direct_changes),
        uncertain_failure_node_ids=sorted(node for node in failures if len(by_failure[node]) != 1),
    )

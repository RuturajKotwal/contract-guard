"""Offline-first M3 run, review, export and smoke commands."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from contractguard.contracts.oasdiff import Oasdiff
from contractguard.llm.ledger import Ledger
from contractguard.llm.models import (
    PROMPT_VERSION,
    REPLAY_VERSION,
    SCHEMA_VERSION,
    GatewayError,
    Limits,
    Replay,
)
from contractguard.registry import unique_object
from contractguard.runs import (
    LEDGER,
    RUNS,
    export_patch,
    load_report,
    read_input,
    review,
    run,
    run_directory,
)
from contractguard.verification.models import Approval, VerificationDisposition

COMMANDS = {"run", "inspect", "review", "export", "benchmark", "budget-init", "budget"}


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    repair = commands.add_parser("run", help="Propose and verify a repair, offline by default")
    repair.add_argument("--fixture", default="transaction_envelope")
    repair.add_argument("--approval", type=Path)
    repair.add_argument("--oasdiff")
    repair.add_argument("--strategy", choices=("llm", "deterministic"), default="llm")
    repair.add_argument("--mode", choices=("mock", "replay", "live"), default="mock")
    repair.add_argument(
        "--model", choices=("deepseek-flash", "deepseek-v4-pro"), default="deepseek-flash"
    )
    repair.add_argument("--limits", type=Path, help="Override safety limits using a JSON file")
    repair.add_argument("--mock-case", choices=("correct", "weak"), default="correct")
    repair.add_argument("--replay", type=Path)
    repair.add_argument("--record-replay", action="store_true")
    repair.add_argument("--allow-live", action="store_true")
    for name in ("inspect", "review", "export"):
        subcommand = commands.add_parser(name)
        subcommand.add_argument("--run-id", required=True)
        if name == "review":
            subcommand.add_argument("--candidate-id", required=True)
            subcommand.add_argument("--decision", choices=("accept", "reject"), required=True)
            subcommand.add_argument("--reason", required=True)
    smoke = commands.add_parser("benchmark", help="Run the single-fixture M3 smoke matrix")
    smoke.add_argument("--approval", type=Path, required=True)
    smoke.add_argument("--oasdiff")
    smoke.add_argument("--live-smoke", action="store_true")
    smoke.add_argument("--allow-live", action="store_true")
    smoke.add_argument("--limits", type=Path)
    commands.add_parser("budget-init", help="Create the live ledger once").add_argument(
        "--limits", type=Path
    )
    commands.add_parser("budget", help="Show current live budget headroom").add_argument(
        "--limits", type=Path
    )


def exit_code(disposition: VerificationDisposition) -> int:
    if disposition in {"verified_candidate", "no_change_needed"}:
        return 0
    return 2 if disposition == "infra_error" else 1


def parse_replay(contents: bytes) -> Replay:
    try:
        raw = json.loads(contents, object_pairs_hook=unique_object)
        if not isinstance(raw, dict):
            raise ValueError("Expected a replay object")
        proposal = raw.get("proposal")
        if (
            type(raw.get("version")) is not int
            or raw["version"] != REPLAY_VERSION
            or raw.get("prompt_version") != PROMPT_VERSION
            or (isinstance(proposal, dict) and proposal.get("schema_version") != SCHEMA_VERSION)
        ):
            raise GatewayError("incompatible_replay_schema", disposition="abstained")
        return Replay.model_validate(raw)
    except (ValueError, RecursionError) as exc:
        raise GatewayError("invalid_replay", disposition="abstained") from exc


def execute(args: argparse.Namespace) -> int:
    command = args.command
    if command == "budget-init":
        Ledger(LEDGER).initialize(
            Limits.model_validate_json(read_input(args.limits, 4096)) if args.limits else None
        )
        print(json.dumps({"ledger": str(LEDGER), "initialized": True}))
        return 0
    if command in {"inspect", "review", "export"}:
        directory = run_directory(RUNS, args.run_id)
        if command == "inspect":
            print(load_report(directory)[0].model_dump_json(indent=2))
        elif command == "review":
            print(
                review(directory, args.candidate_id, args.decision, args.reason).model_dump_json(
                    indent=2
                )
            )
        else:
            print(export_patch(directory), end="")
        return 0
    limits = Limits.model_validate_json(read_input(args.limits, 4096)) if args.limits else Limits()
    if command == "budget":
        remaining = Ledger(LEDGER).remaining("", limits)
        print(json.dumps({"remaining_nano": remaining, "accounting": "application_estimate"}))
        return 0

    approval = (
        Approval.model_validate_json(read_input(args.approval, 4096)) if args.approval else None
    )
    adapter = Oasdiff(args.oasdiff)
    if command == "benchmark":
        if args.live_smoke:
            if (
                not args.allow_live
                or limits.attempts != 1
                or limits.concurrent != 1
                or limits.thinking
            ):
                raise ValueError(
                    "A live smoke requires explicit opt-in, one attempt and thinking disabled"
                )
            result = run(
                "transaction_envelope",
                approval,
                adapter=adapter,
                mode="live",
                allow_live=True,
                limits=limits,
            )
            print(result.model_dump_json(indent=2))
            return exit_code(result.verification.disposition)
        if args.allow_live:
            raise ValueError("The offline benchmark uses mock responses")
        return offline_smoke(approval, adapter, limits)

    if bool(args.replay) != (args.mode == "replay"):
        raise ValueError("Replay mode requires a replay record")
    if (
        args.allow_live
        and args.mode != "live"
        or args.strategy == "deterministic"
        and args.mode != "mock"
    ):
        raise ValueError("The selected strategy and execution mode are incompatible")
    replay = parse_replay(read_input(args.replay, 16_384)) if args.replay else None
    report = run(
        args.fixture,
        approval,
        adapter=adapter,
        strategy=args.strategy,
        mode=args.mode,
        model=args.model,
        limits=limits,
        allow_live=args.allow_live,
        replay=replay,
        mock_case=args.mock_case,
        record_replay=args.record_replay,
    )
    print(report.model_dump_json(indent=2))
    return exit_code(report.verification.disposition)


def offline_smoke(approval: Approval | None, adapter: Oasdiff, limits: Limits) -> int:
    baseline = run("transaction_envelope", approval, adapter=adapter, strategy="deterministic")
    correct = run("transaction_envelope", approval, adapter=adapter, limits=limits)
    weak = run("transaction_envelope", approval, adapter=adapter, limits=limits, mock_case="weak")
    rows = [report.verification.disposition for report in (baseline, correct, weak)]
    print(
        json.dumps(
            {
                "schema_version": "m3-smoke-1",
                "runs": [report.model_dump(mode="json") for report in (baseline, correct, weak)],
            },
            indent=2,
        )
    )
    return 0 if rows == ["verified_candidate", "verified_candidate", "rejected"] else 1

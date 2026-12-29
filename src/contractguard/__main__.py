"""Local entry points for registered analysis and deterministic verification."""

import argparse
import os
import stat
from pathlib import Path

from contractguard.analysis import analyze
from contractguard.contracts.oasdiff import Oasdiff
from contractguard.models import AnalysisReport
from contractguard.verification.models import Approval, VerificationReport
from contractguard.verification.policy import MAX_PATCH_BYTES, Refusal, approve
from contractguard.verification.verify import verify


def read_input(path: Path, limit: int) -> bytes:
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Expected a regular input file")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Input file exceeds the size limit")
    return data


def markdown(report: VerificationReport) -> str:
    lines = [
        "# ContractGuard verification",
        "",
        f"Disposition **{report.disposition}**",
        "",
        f"Run `{report.run_id}` · policy `{report.policy_version}`"
        f" · {report.duration_seconds:.2f} s",
    ]
    if report.candidate is not None:
        lines.extend(["", f"Candidate diff SHA-256 `{report.candidate.patch_sha256}`"])
    lines.extend(["", "| Gate | Outcome | Reason |", "| --- | --- | --- |"])
    for check in report.checks:
        lines.append(f"| {check.gate} | {check.outcome} | `{check.issue.code}` |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(prog="contractguard")
    commands = parser.add_subparsers(dest="command", required=True)
    analysis = commands.add_parser("analyze", help="Analyze a registered fixture")
    confirm = commands.add_parser(
        "approve", help="Bind an explicit change decision to analysis inputs"
    )
    confirmation = commands.add_parser("verify", help="Run deterministic verification")
    for command in (analysis, confirmation):
        command.add_argument("--fixture", default="transaction_envelope")
        command.add_argument("--oasdiff", help="Path to the pinned oasdiff executable")
    confirm.add_argument("--analysis", type=Path, required=True)
    confirm.add_argument("--change-id", required=True)
    confirm.add_argument("--reason", required=True)
    confirmation.add_argument("--approval", type=Path)
    candidate = confirmation.add_mutually_exclusive_group()
    candidate.add_argument("--reference", choices=("correct", "weak"))
    candidate.add_argument("--patch", type=Path)
    confirmation.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    if args.command == "analyze":
        report = analyze(args.fixture, adapter=Oasdiff(args.oasdiff))
        print(report.model_dump_json(indent=2))
        if report.disposition in {"awaiting_change_approval", "no_change_needed"}:
            return 0
        return 2 if report.disposition == "infra_error" else 1
    try:
        if args.command == "approve":
            saved = AnalysisReport.model_validate_json(read_input(args.analysis, 1024 * 1024))
            decision = approve(saved, args.change_id, args.reason)
            print(decision.model_dump_json(indent=2))
            return 0
        approved = (
            Approval.model_validate_json(read_input(args.approval, 4096)) if args.approval else None
        )
        patch = read_input(args.patch, MAX_PATCH_BYTES).decode() if args.patch else None
    except Refusal as exc:
        parser.error(str(exc))
    except (OSError, ValueError) as exc:
        parser.error(f"Cannot load the requested input ({type(exc).__name__})")
    result = verify(
        args.fixture, approved, adapter=Oasdiff(args.oasdiff), reference=args.reference, patch=patch
    )
    print(markdown(result) if args.format == "markdown" else result.model_dump_json(indent=2))
    if result.disposition in {"verified_candidate", "no_change_needed"}:
        return 0
    return 2 if result.disposition == "infra_error" else 1


if __name__ == "__main__":
    raise SystemExit(main())

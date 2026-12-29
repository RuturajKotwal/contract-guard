"""Emit a machine-readable M1 analysis report."""

import argparse

from contractguard.analysis import analyze
from contractguard.contracts.oasdiff import Oasdiff


def main() -> int:
    parser = argparse.ArgumentParser(prog="contractguard")
    commands = parser.add_subparsers(dest="command", required=True)
    analysis = commands.add_parser("analyze", help="Analyze a registered fixture")
    analysis.add_argument("--fixture", default="transaction_envelope")
    analysis.add_argument("--oasdiff", help="Path to the pinned oasdiff executable")
    args = parser.parse_args()
    report = analyze(args.fixture, adapter=Oasdiff(args.oasdiff))
    print(report.model_dump_json(indent=2))
    if report.disposition in {"awaiting_change_approval", "no_change_needed"}:
        return 0
    return 2 if report.disposition == "infra_error" else 1


if __name__ == "__main__":
    raise SystemExit(main())

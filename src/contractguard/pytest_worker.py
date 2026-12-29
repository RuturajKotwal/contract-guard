"""Record native Pytest node IDs and phases for the trusted fixture runner."""

from collections.abc import Generator
from pathlib import Path

import pytest

from contractguard.models import EvidenceModel, TestPhase
from contractguard.process import clean_text


class SessionEvidence(EvidenceModel):
    exit_code: int
    collected: list[str]
    phases: dict[str, list[TestPhase]]
    collection_errors: list[str]


class Capture:
    def __init__(self) -> None:
        self.workspace = Path.cwd()
        self.collected: list[str] = []
        self.phases: dict[str, list[TestPhase]] = {}
        self.collection_errors: list[str] = []

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.collected = [item.nodeid for item in session.items]

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.collection_errors.append(clean_text(report.longreprtext, self.workspace, 1000))

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[None]
    ) -> Generator[None, pytest.TestReport, pytest.TestReport]:
        report = yield
        detail, location = None, None
        if call.excinfo is not None:
            detail = clean_text(call.excinfo.exconly(), self.workspace, 1000)
            if call.excinfo.traceback:
                last = call.excinfo.traceback[-1]
                location = clean_text(f"{last.path}:{last.lineno + 1}", self.workspace, 500)
        elif report.failed or report.skipped:
            detail = clean_text(report.longreprtext, self.workspace, 1000)

        self.phases.setdefault(item.nodeid, []).append(
            TestPhase(
                phase=report.when,
                outcome=report.outcome,
                expected_failure=hasattr(report, "wasxfail"),
                detail=detail,
                failure_location=location,
            )
        )
        return report

    def evidence(self, exitstatus: int) -> SessionEvidence:
        return SessionEvidence(
            exit_code=int(exitstatus),
            collected=self.collected,
            phases=self.phases,
            collection_errors=self.collection_errors,
        )

    def pytest_sessionfinish(self, exitstatus: int) -> None:
        evidence = self.evidence(exitstatus)
        (self.workspace / "results.json").write_text(evidence.model_dump_json(), encoding="utf-8")


def main() -> int:
    return int(
        pytest.main(
            [
                "-c",
                "pytest.ini",
                "--confcutdir=.",
                "-q",
                "--tb=no",
                "--show-capture=no",
                "-p",
                "no:cacheprovider",
                "tests",
            ],
            plugins=[Capture()],
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())

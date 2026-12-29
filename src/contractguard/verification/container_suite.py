"""Run a registered suite and emit exact Pytest session evidence."""

import sys
from collections.abc import Iterator

import pytest
from httpx2 import Client

from contractguard.pytest_worker import Capture
from contractguard.verification.container_client import fixture_client
from contractguard.verification.isolation import check_runtime

EVIDENCE_PREFIX = "CONTRACTGUARD_SESSION "


class StreamCapture(Capture):
    def pytest_sessionfinish(self, exitstatus: int) -> None:
        # The input workspace is read-only. Emit evidence after Pytest returns.
        pass


@pytest.fixture
def client() -> Iterator[Client]:
    with fixture_client() as connection:
        yield connection


def main() -> int:
    check_runtime(readonly_channel=True)
    capture = StreamCapture()
    result = int(
        pytest.main(
            [
                "-c",
                "/payload/pytest.ini",
                "-q",
                "--tb=no",
                "--show-capture=no",
                "-p",
                "no:cacheprovider",
                *sys.argv[1:],
            ],
            plugins=[capture, sys.modules[__name__]],
        )
    )
    print(EVIDENCE_PREFIX + capture.evidence(result).model_dump_json(), flush=True)
    return result


if __name__ == "__main__":
    raise SystemExit(main())

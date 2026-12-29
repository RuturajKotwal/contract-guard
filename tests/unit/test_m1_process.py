import sys
from pathlib import Path

import pytest

from contractguard.contracts.oasdiff import parse_findings
from contractguard.errors import AnalysisError
from contractguard.process import MAX_OUTPUT_BYTES, ProcessResult, run_process


@pytest.mark.parametrize(
    ("code", "stdout", "reason"),
    [
        (1, b"[]", "diff_inconsistent_exit"),
        (0, b'[{"id":"test","text":"finding","level":3}]', "diff_inconsistent_exit"),
        (0, b'{"bad":"shape"}', "diff_invalid_output"),
        (0, b'[{"id":"test","text":"finding","level":"3"}]', "diff_invalid_output"),
        (102, b"", "diff_exit_error"),
    ],
)
def test_oasdiff_evidence_fails_closed(
    tmp_path: Path, code: int, stdout: bytes, reason: str
) -> None:
    with pytest.raises(AnalysisError) as caught:
        parse_findings(ProcessResult(code, stdout, b"", 0.1), "breaking", 2, tmp_path)
    assert caught.value.disposition == "infra_error"
    assert caught.value.issue.code == reason


def test_local_process_has_a_deadline(tmp_path: Path) -> None:
    result = run_process([sys.executable, "-c", "import time; time.sleep(20)"], tmp_path, 0.1)
    assert result.error == "timeout"
    assert result.exit_code != 0


def test_local_process_stops_on_output_limit(tmp_path: Path) -> None:
    result = run_process(
        [sys.executable, "-c", f"print('z' * {MAX_OUTPUT_BYTES + 100})"], tmp_path, 5
    )
    assert result.error == "output_limit"
    assert len(result.stdout) == MAX_OUTPUT_BYTES

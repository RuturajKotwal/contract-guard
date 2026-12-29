"""Run the trusted reference patches through real Pytest invocations."""

import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures" / "transaction_envelope"


@pytest.mark.parametrize(
    ("variant", "patch", "expected_failure"),
    [
        pytest.param("v1", None, None, id="original-v1-passes"),
        pytest.param("v2", None, "expected a transaction list", id="original-v2-breaks"),
        pytest.param("v2", "correct", None, id="correct-v2-passes"),
        pytest.param(
            "wrong_id", "correct", "unexpected transaction identities", id="correct-kills-id"
        ),
        pytest.param(
            "missing_transaction",
            "correct",
            "expected two transactions",
            id="correct-kills-missing",
        ),
        pytest.param("v2", "weak", None, id="weak-v2-passes"),
        pytest.param("wrong_id", "weak", None, id="weak-misses-id"),
        pytest.param(
            "missing_transaction", "weak", "expected two transactions", id="weak-kills-missing"
        ),
    ],
)
def test_fixture_matrix(
    tmp_path: Path, variant: str, patch: str | None, expected_failure: str | None
) -> None:
    shutil.copytree(
        FIXTURE / "tests", tmp_path / "tests", ignore=shutil.ignore_patterns("__pycache__")
    )
    config = tmp_path / "pytest.ini"
    config.write_text("[pytest]\n", encoding="utf-8")
    report = tmp_path / "results.xml"
    env = {
        "PATH": os.defpath,
        "PYTHONPATH": str(ROOT),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "CONTRACTGUARD_FIXTURE_VARIANT": variant,
    }

    if patch is not None:
        git = shutil.which("git")
        assert git is not None, "Git is required to apply the trusted reference patches"
        subprocess.run(
            [git, "apply", "--whitespace=error", str(FIXTURE / "patches" / f"{patch}.patch")],
            cwd=tmp_path,
            env=env,
            timeout=10,
            check=True,
        )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-c",
            str(config),
            "--junitxml",
            str(report),
            "tests",
        ],
        cwd=tmp_path,
        env=env,
        timeout=30,
        capture_output=True,
        text=True,
    )

    expected_exit = pytest.ExitCode.OK if expected_failure is None else pytest.ExitCode.TESTS_FAILED
    assert result.returncode == expected_exit, result.stdout + result.stderr
    cases = ET.parse(report).findall("./testsuite/testcase")
    assert len(cases) == 2, result.stdout
    by_name = {case.attrib["name"]: case for case in cases}
    assert by_name.keys() == {"test_lists_transactions", "test_health"}, result.stdout
    assert len(by_name["test_health"]) == 0, result.stdout

    transactions_case = by_name["test_lists_transactions"]
    if expected_failure is None:
        assert len(transactions_case) == 0, result.stdout
    else:
        assert len(transactions_case) == 1, result.stdout
        failure = transactions_case.find("failure")
        assert failure is not None, result.stdout
        assert failure.attrib["message"].startswith(f"AssertionError: {expected_failure}"), (
            result.stdout
        )

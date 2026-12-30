from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

import pytest

from contractguard.llm.ledger import Charge, Ledger
from contractguard.llm.models import GatewayError, Limits, Usage


def charge(name: str, *, amount: int = 100, run_id: str | None = None, attempt: int = 1) -> Charge:
    return Charge(name, run_id or name, "change", attempt, "deepseek-flash", "test", amount)


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    result = Ledger(tmp_path / "usage.sqlite3")
    result.initialize()
    return result


@pytest.mark.parametrize("dimension", ["total", "daily", "run"])
def test_budget_reservation_blocks_before_send(ledger: Ledger, dimension: str) -> None:
    limits = Limits.model_validate({f"{dimension}_nano": 99})
    with pytest.raises(GatewayError, match=f"budget_{dimension}"):
        ledger.reserve(charge("a"), limits)


def test_persistence_and_separate_token_fields(ledger: Ledger) -> None:
    limits = Limits(total_nano=199, daily_nano=1000, run_nano=1000)
    first = charge("a")
    ledger.reserve(first, limits)
    ledger.settle(first, limits, usage=Usage(cached=5, uncached=2, output=1), estimated_nano=100)
    restarted = Ledger(ledger.path)
    with pytest.raises(GatewayError, match="budget_total"):
        restarted.reserve(charge("b"), limits)
    with restarted.transaction() as db:
        assert db.execute(
            "SELECT cached, uncached, output, state, accounted_nano FROM requests"
        ).fetchall() == [(5, 2, 1, "estimated", 100)]


def test_pending_concurrency_slot_survives_restart(ledger: Ledger) -> None:
    limits = Limits()
    first = charge("a")
    ledger.reserve(first, limits)
    with pytest.raises(GatewayError, match="concurrency_limit"):
        Ledger(ledger.path).reserve(charge("b"), limits)
    accounted, basis, _ = ledger.settle(first, limits)
    assert (accounted, basis) == (100, "ambiguous")
    ledger.reserve(charge("b"), limits)


def test_concurrent_budget_reservation_is_atomic(ledger: Ledger) -> None:
    gate = Barrier(2)
    limits = Limits(total_nano=150)

    def try_reserve(name: str) -> str:
        gate.wait(timeout=5)
        try:
            Ledger(ledger.path).reserve(charge(name), limits)
        except GatewayError as exc:
            return exc.code
        return "reserved"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(try_reserve, ("a", "b")))
    assert results == ["budget_total", "reserved"]
    assert ledger.remaining("", limits)["total"] == 50


def test_daily_limit_uses_utc_reservation_day(ledger: Ledger) -> None:
    limits = Limits(daily_nano=150)
    day = datetime(2026, 12, 30, 23, 55, tzinfo=UTC)
    first = charge("a")
    ledger.reserve(first, limits, day)
    ledger.settle(first, limits)
    with pytest.raises(GatewayError, match="budget_daily"):
        ledger.reserve(charge("b"), limits, day)
    ledger.reserve(charge("b"), limits, day + timedelta(minutes=10))


def test_per_run_budget_and_attempt_limit(ledger: Ledger) -> None:
    first = charge("a", run_id="run")
    ledger.reserve(first, Limits())
    ledger.settle(first, Limits(), estimated_nano=100)
    second = charge("b", run_id="run", attempt=2)
    with pytest.raises(GatewayError, match="budget_run"):
        ledger.reserve(second, Limits(run_nano=199))
    with pytest.raises(GatewayError, match="attempt_limit"):
        ledger.reserve(second, Limits(attempts=1))
    ledger.reserve(second, Limits())


def test_over_limit_usage_halts_future_attempts(ledger: Ledger) -> None:
    first = charge("a")
    ledger.reserve(first, Limits())
    accounted, basis, _ = ledger.settle(first, Limits(), estimated_nano=101)
    assert accounted == 101 and basis == "over_limit"
    with pytest.raises(GatewayError, match="ledger_halted"):
        Ledger(ledger.path).reserve(charge("b"), Limits())


def test_missing_ledger_does_not_initialize_implicitly(tmp_path: Path) -> None:
    path = tmp_path / "missing.sqlite3"
    with pytest.raises(GatewayError, match="ledger_unavailable"):
        Ledger(path).reserve(charge("a"), Limits())
    assert not path.exists()


def test_persistent_ceiling_cannot_be_raised_by_a_run_override(tmp_path: Path) -> None:
    path = tmp_path / "profile.sqlite3"
    Ledger(path).initialize(Limits(total_nano=150))
    restarted = Ledger(path)
    restarted.reserve(charge("a"), Limits())
    with pytest.raises(GatewayError, match="budget_total"):
        Ledger(path).reserve(charge("b"), Limits())

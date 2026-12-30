"""Durable budget reservations and peak-price token reconciliation."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from contractguard.llm.models import GatewayError, Limits, Usage

DDL = """
BEGIN IMMEDIATE;
CREATE TABLE ledger_state (
    halted INTEGER NOT NULL CHECK(halted IN (0, 1)),
    total_nano INTEGER NOT NULL,
    daily_nano INTEGER NOT NULL,
    run_nano INTEGER NOT NULL,
    attempts INTEGER NOT NULL,
    concurrent INTEGER NOT NULL
);
CREATE TABLE requests (
    request_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    utc_day TEXT NOT NULL,
    model TEXT NOT NULL,
    pricing_version TEXT NOT NULL,
    reserved_nano INTEGER NOT NULL CHECK(reserved_nano > 0),
    accounted_nano INTEGER NOT NULL CHECK(accounted_nano >= 0),
    state TEXT NOT NULL
        CHECK(state IN ('pending', 'estimated', 'ambiguous', 'over_limit', 'unsent')),
    cached INTEGER,
    uncached INTEGER,
    output INTEGER,
    finished_at TEXT,
    UNIQUE (run_id, attempt)
);
CREATE INDEX requests_utc_day ON requests(utc_day);
PRAGMA user_version = 1;
"""


@dataclass(frozen=True)
class Charge:
    request_id: str
    run_id: str
    change_id: str
    attempt: int
    model: str
    pricing_version: str
    reserved_nano: int


class Ledger:
    def __init__(self, path: Path) -> None:
        self.path = path.absolute()

    def initialize(self, ceilings: Limits | None = None) -> None:
        limits = ceilings or Limits()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
            with self._connection() as db, db:
                db.executescript(DDL)
                db.execute(
                    "INSERT INTO ledger_state VALUES (0, ?, ?, ?, ?, ?)",
                    (
                        limits.total_nano,
                        limits.daily_nano,
                        limits.run_nano,
                        limits.attempts,
                        limits.concurrent,
                    ),
                )
        except FileExistsError as exc:
            raise GatewayError("ledger_already_exists") from exc
        except (OSError, sqlite3.Error) as exc:
            raise GatewayError("ledger_unavailable") from exc

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        try:
            db = sqlite3.connect(f"{self.path.as_uri()}?mode=rw", uri=True, timeout=3)
            try:
                yield db
            finally:
                db.close()
        except sqlite3.Error as exc:
            raise GatewayError("ledger_unavailable") from exc

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._connection() as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone() != (1,):
                raise GatewayError("ledger_version_unknown")
            yield db

    @staticmethod
    def _policy(db: sqlite3.Connection) -> tuple[bool, Limits]:
        rows = db.execute(
            "SELECT halted, total_nano, daily_nano, run_nano, attempts, concurrent "
            "FROM ledger_state"
        ).fetchall()
        if len(rows) != 1 or rows[0][0] not in (0, 1):
            raise GatewayError("ledger_policy_unavailable")
        halted, total, daily, run, attempts, concurrent = rows[0]
        try:
            return bool(halted), Limits(
                total_nano=total,
                daily_nano=daily,
                run_nano=run,
                attempts=attempts,
                concurrent=concurrent,
            )
        except ValueError as exc:
            raise GatewayError("ledger_policy_unavailable") from exc

    @staticmethod
    def _remaining(
        db: sqlite3.Connection, limits: Limits, ceiling: Limits, run_id: str, day: str
    ) -> dict[str, int]:
        total, daily, run = db.execute(
            """
            SELECT COALESCE(SUM(accounted_nano), 0),
                   COALESCE(SUM(CASE WHEN utc_day = ? THEN accounted_nano END), 0),
                   COALESCE(SUM(CASE WHEN run_id = ? THEN accounted_nano END), 0)
            FROM requests
            """,
            (day, run_id),
        ).fetchone()
        return {
            "total": min(limits.total_nano, ceiling.total_nano) - int(total),
            "daily": min(limits.daily_nano, ceiling.daily_nano) - int(daily),
            "run": min(limits.run_nano, ceiling.run_nano) - int(run),
        }

    def reserve(
        self, charge: Charge, limits: Limits, now: datetime | None = None
    ) -> dict[str, int]:
        time = now or datetime.now(UTC)
        day = time.astimezone(UTC).date().isoformat()
        with self.transaction() as db:
            halted, ceiling = self._policy(db)
            if halted:
                raise GatewayError("ledger_halted", disposition="abstained")
            remaining = self._remaining(db, limits, ceiling, charge.run_id, day)
            for dimension, available in remaining.items():
                if charge.reserved_nano > available:
                    raise GatewayError(f"budget_{dimension}", disposition="abstained")
            (active,) = db.execute(
                "SELECT COUNT(*) FROM requests WHERE state = 'pending'"
            ).fetchone()
            if active >= min(limits.concurrent, ceiling.concurrent):
                raise GatewayError("concurrency_limit", disposition="abstained")
            (attempts,) = db.execute(
                "SELECT COUNT(*) FROM requests WHERE run_id = ?", (charge.run_id,)
            ).fetchone()
            if (
                not 0 <= attempts < min(limits.attempts, ceiling.attempts)
                or charge.attempt != attempts + 1
            ):
                raise GatewayError("attempt_limit", disposition="abstained")
            db.execute(
                """
                INSERT INTO requests
                (request_id, run_id, change_id, attempt, started_at, utc_day, model,
                 pricing_version, reserved_nano, accounted_nano, state)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                """,
                (
                    charge.request_id,
                    charge.run_id,
                    charge.change_id,
                    charge.attempt,
                    time.isoformat(),
                    day,
                    charge.model,
                    charge.pricing_version,
                    charge.reserved_nano,
                    charge.reserved_nano,
                ),
            )
            return {key: value - charge.reserved_nano for key, value in remaining.items()}

    def remaining(self, run_id: str, limits: Limits) -> dict[str, int]:
        with self.transaction() as db:
            _, ceiling = self._policy(db)
            return self._remaining(
                db, limits, ceiling, run_id, datetime.now(UTC).date().isoformat()
            )

    def settle(
        self,
        charge: Charge,
        limits: Limits,
        *,
        usage: Usage | None = None,
        estimated_nano: int | None = None,
        over_limit: bool = False,
        unsent: bool = False,
    ) -> tuple[int, str, dict[str, int]]:
        accounted = charge.reserved_nano
        state = "ambiguous"
        if unsent:
            accounted, state = 0, "unsent"
        elif estimated_nano is not None:
            accounted, state = estimated_nano, "estimated"
        if over_limit or accounted > charge.reserved_nano:
            accounted, state = max(accounted, charge.reserved_nano), "over_limit"
        with self.transaction() as db:
            _, ceiling = self._policy(db)
            updated = db.execute(
                """
                UPDATE requests SET accounted_nano = ?, state = ?, cached = ?, uncached = ?,
                                    output = ?, finished_at = ?
                WHERE request_id = ? AND state = 'pending'
                """,
                (
                    accounted,
                    state,
                    usage.cached if usage else None,
                    usage.uncached if usage else None,
                    usage.output if usage else None,
                    datetime.now(UTC).isoformat(),
                    charge.request_id,
                ),
            )
            if updated.rowcount != 1:
                raise GatewayError("reservation_missing")
            if state == "over_limit":
                db.execute("UPDATE ledger_state SET halted = 1")
            return (
                accounted,
                state,
                self._remaining(
                    db, limits, ceiling, charge.run_id, datetime.now(UTC).date().isoformat()
                ),
            )

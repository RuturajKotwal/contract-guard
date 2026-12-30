import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

import contractguard.llm.gateway as gateway_module
from contractguard.llm.gateway import (
    Event,
    Gateway,
    mock_reply,
    pricing_for,
    request_context,
    validate_proposal,
)
from contractguard.llm.ledger import Ledger
from contractguard.llm.models import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    GatewayError,
    Limits,
    ModelName,
    Pricing,
    Rates,
    Replay,
    Reply,
    Usage,
)
from contractguard.llm_cli import parse_replay
from contractguard.registry import load_fixture
from contractguard.verification.policy import PATCH_PATH, TARGET, ProposalContext, Scope, apply_diff


@pytest.fixture
def context() -> ProposalContext:
    fixture = load_fixture("transaction_envelope")
    return ProposalContext(
        "unit-run",
        Scope("cg_" + "a" * 64, PATCH_PATH, TARGET, "get", "/transactions", "items"),
        fixture.manifest_sha256,
        fixture.files[PATCH_PATH],
        "expected_list_got_envelope",
    )


class Fake:
    def __init__(self, ledger: Ledger, replies: list[Reply]) -> None:
        self.ledger = ledger
        self.replies = iter(replies)
        self.calls = 0

    def send(self, model: str, system: str, user: str, limits: Limits) -> Reply:
        with self.ledger.transaction() as db:
            assert db.execute("SELECT COUNT(*) FROM requests WHERE state='pending'").fetchone() == (
                1,
            )
        self.calls += 1
        return next(self.replies)


@pytest.fixture
def funded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Ledger:
    ledger = Ledger(tmp_path / "budget.sqlite3")
    ledger.initialize()
    monkeypatch.setenv("CONTRACTGUARD_LIVE_ENABLED", "1")
    monkeypatch.setenv("CONTRACTGUARD_LIVE_KILL_SWITCH", "0")
    monkeypatch.delenv("CI", raising=False)

    def dated(model: ModelName) -> tuple[Pricing, Rates]:
        return pricing_for(model, date(2026, 12, 30))

    monkeypatch.setattr(gateway_module, "pricing_for", dated)
    return ledger


def offline_factory() -> Fake:
    raise AssertionError("Offline mode touched the provider")


def test_mock_and_replay_stay_offline(context: ProposalContext, tmp_path: Path) -> None:
    events: list[Event] = []
    ledger = Ledger(tmp_path / "budget.sqlite3")
    mock = Gateway(ledger=ledger, emit=events.append, provider_factory=offline_factory)
    diff = mock(context)
    assert diff.splitlines()[:2] == [f"--- a/{PATCH_PATH}", f"+++ b/{PATCH_PATH}"]
    assert apply_diff(context.test_source, diff, PATCH_PATH) == context.test_source.replace(
        b"    transactions = response.json()\n", b'    transactions = response.json()["items"]\n'
    )
    assert mock.accepted_edit is not None
    fingerprint = request_context(context)[1]
    recorded = Replay(
        model="deepseek-flash", context_sha256=fingerprint, proposal=mock.accepted_edit
    )
    replay = Gateway(
        mode="replay",
        ledger=ledger,
        replay=recorded,
        emit=events.append,
        provider_factory=offline_factory,
    )
    assert replay(context) == diff
    assert not ledger.path.exists()
    assert {event.accounted_nano for event in events if event.kind == "request_finished"} == {0}
    assert [event.mode for event in events if event.response_validation == "accepted"] == [
        "mock",
        "replay",
    ]
    with pytest.raises(GatewayError, match="replay_context_mismatch"):
        replay(replace(context, manifest_sha256="b" * 64))


def test_prompt_only_contains_approved_synthetic_context(context: ProposalContext) -> None:
    raw, _ = request_context(context)
    parsed = json.loads(raw)
    assert set(parsed) == {"change_id", "change", "failure", "test_source"}
    assert "settlement-999" not in raw
    assert "next_cursor" not in raw
    assert "oracle" not in raw
    assert "patches/" not in raw


@pytest.mark.parametrize(
    ("case", "code"),
    [
        ("malformed", "invalid_proposal_schema"),
        ("duplicated", "invalid_proposal_schema"),
        ("truncated", "truncated_response"),
        ("extra", "invalid_proposal_schema"),
        ("bad_path", "invalid_proposal_schema"),
        ("wrong_change", "proposal_out_of_scope"),
        ("missing_usage", "provider_usage_missing"),
        ("rate_limit", "rate_limit"),
        ("timeout", "provider_timeout"),
        ("network", "provider_network"),
        ("auth", "authentication"),
        ("balance", "insufficient_balance"),
        ("output_limit", "usage_over_limit"),
        ("input_usage_limit", "usage_over_limit"),
    ],
)
def test_live_gateway_against_simulated_provider(
    context: ProposalContext, funded: Ledger, case: str, code: str
) -> None:
    good = mock_reply(context, "correct", 100)
    assert good.content
    payload = json.loads(good.content)
    broken = {
        "malformed": replace(good, content="SENSITIVE_BOGUS_TEXT{"),
        "duplicated": replace(
            good, content=good.content[:-1] + f',"schema_version":"{SCHEMA_VERSION}"}}'
        ),
        "truncated": replace(good, finish="length"),
        "extra": replace(good, content=json.dumps(payload | {"execute": "SENSITIVE_BOGUS_TEXT"})),
        "bad_path": replace(good, content=json.dumps(payload | {"path": "../service.py"})),
        "wrong_change": replace(good, content=json.dumps(payload | {"change_id": "wrong"})),
        "missing_usage": replace(good, usage=None),
        "rate_limit": Reply(error="rate_limit", http_status=429),
        "timeout": Reply(error="provider_timeout"),
        "network": Reply(error="provider_network"),
        "auth": Reply(error="authentication", http_status=401),
        "balance": Reply(error="insufficient_balance", http_status=402),
        "output_limit": replace(good, usage=Usage(cached=0, uncached=100, output=2049)),
        "input_usage_limit": replace(good, usage=Usage(cached=0, uncached=8001, output=10)),
    }[case]
    fake = Fake(funded, [broken, broken])
    events: list[Event] = []
    gateway = Gateway(
        mode="live",
        ledger=funded,
        emit=events.append,
        allow_live=True,
        delay=lambda _: None,
        provider_factory=lambda: fake,
    )
    with pytest.raises(GatewayError, match=code):
        gateway(context)
    assert fake.calls == (2 if case == "rate_limit" else 1)
    assert "SENSITIVE_BOGUS_TEXT" not in str([event.model_dump_json() for event in events])
    completed = [event for event in events if event.kind == "request_finished"]
    assert len(completed) == fake.calls
    for report in completed:
        if broken.usage is None:
            assert report.reserved_nano == report.accounted_nano == 4_857_600
            assert report.accounting_basis == "ambiguous"
        else:
            assert report.usage == broken.usage


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"original_code": "transactions = response.json()"}, "edit_original_missing"),
        ({"original_code": "    transactions = response.json() "}, "edit_original_missing"),
        ({"original_code": "from fastapi.testclient import TestClient"}, "edit_out_of_scope"),
        ({"replacement_code": "    transactions = response.json()"}, "edit_no_change"),
        ({"replacement_code": "    pass\n    pass"}, "invalid_proposal_schema"),
        ({"replacement_code": "    pass\r"}, "invalid_proposal_schema"),
        ({"replacement_code": "    pass\x00"}, "invalid_proposal_schema"),
        ({"replacement_code": " "}, "invalid_proposal_schema"),
        ({"replacement_code": "é" * 129}, "invalid_proposal_schema"),
        ({"replacement_code": "a" * 257}, "invalid_proposal_schema"),
        ({"replacement_code": None}, "invalid_proposal_schema"),
        ({"schema_version": "1"}, "invalid_proposal_schema"),
    ],
)
def test_rejects_invalid_edits(
    context: ProposalContext, changes: dict[str, object], code: str
) -> None:
    good = mock_reply(context, "correct", 100)
    assert good.content
    payload = json.loads(good.content) | changes
    with pytest.raises(GatewayError, match=code):
        validate_proposal(replace(good, content=json.dumps(payload)), context)


def test_rejects_ambiguous_line_even_when_one_match_is_in_the_target(
    context: ProposalContext,
) -> None:
    duplicate = b"\n\ndef other_function():\n    transactions = response.json()\n"
    ambiguous = replace(context, test_source=context.test_source + duplicate)
    with pytest.raises(GatewayError, match="edit_original_ambiguous"):
        validate_proposal(mock_reply(context, "correct", 100), ambiguous)


def test_replay_schema_is_explicitly_versioned(context: ProposalContext) -> None:
    reply = mock_reply(context, "correct", 100)
    assert reply.content
    current = {
        "version": 2,
        "prompt_version": PROMPT_VERSION,
        "model": "deepseek-flash",
        "context_sha256": request_context(context)[1],
        "proposal": json.loads(reply.content),
    }

    def encoded(row: dict[str, object]) -> bytes:
        return json.dumps(row).encode()

    assert parse_replay(encoded(current)).version == 2
    legacy = current | {
        "version": 1,
        "prompt_version": "envelope-v1",
        "proposal": {
            "schema_version": "1",
            "change_id": context.scope.change_id,
            "path": PATCH_PATH,
            "unified_diff": "legacy diff",
        },
    }
    for row in (
        legacy,
        current | {"version": 1},
        current | {"prompt_version": "envelope-v1"},
        current | {"proposal": legacy["proposal"]},
    ):
        with pytest.raises(GatewayError, match="incompatible_replay_schema"):
            parse_replay(encoded(row))


def test_rate_limit_retry_and_reconcile_success(context: ProposalContext, funded: Ledger) -> None:
    good = replace(
        mock_reply(context, "correct", 125), usage=Usage(cached=25, uncached=100, output=30)
    )
    fake = Fake(funded, [Reply(error="rate_limit", http_status=429), good])
    events: list[Event] = []
    gateway = Gateway(
        mode="live",
        ledger=funded,
        emit=events.append,
        allow_live=True,
        provider_factory=lambda: fake,
        delay=lambda _: None,
    )
    assert gateway(context)
    results = [event for event in events if event.kind == "request_finished"]
    assert [(event.attempt, event.accounted_nano) for event in results] == [
        (1, 4_857_600),
        (2, 66_150),
    ]


def test_budget_or_input_limit_blocks_network(context: ProposalContext, funded: Ledger) -> None:
    events: list[Event] = []
    for limits, code in [
        (Limits(input_tokens=50), "input_token_limit"),
        (Limits(run_nano=10), "budget_run"),
    ]:
        fake = Fake(funded, [])
        gateway = Gateway(
            mode="live",
            ledger=funded,
            emit=events.append,
            limits=limits,
            allow_live=True,
            provider_factory=lambda: fake,
        )
        with pytest.raises(GatewayError, match=code):
            gateway(context)
        assert not fake.calls
    assert any(event.kind == "request_blocked" and event.code == "budget_run" for event in events)


def test_disabled_and_killed_prevent_live_factory(
    context: ProposalContext,
    funded: Ledger,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def deny(expected: str, *, allow: bool = True) -> None:
        gateway = Gateway(
            mode="live",
            ledger=funded,
            emit=lambda _: None,
            allow_live=allow,
            provider_factory=offline_factory,
        )
        with pytest.raises(GatewayError, match=expected):
            gateway(context)

    deny("live_disabled", allow=False)
    monkeypatch.setenv("CI", "true")
    deny("live_disabled")
    monkeypatch.delenv("CI")
    monkeypatch.setenv("CONTRACTGUARD_LIVE_KILL_SWITCH", "1")
    deny("live_disabled")
    monkeypatch.setenv("CONTRACTGUARD_LIVE_KILL_SWITCH", "0")
    funded.path.with_name("STOP_LIVE").touch()
    deny("live_killed")


def test_kill_switch_between_reservation_and_dispatch_releases_unsent_cost(
    context: ProposalContext,
    funded: Ledger,
) -> None:
    events: list[Event] = []
    fake = Fake(funded, [])

    def stop_after_reserve(event: Event) -> None:
        events.append(event)
        if event.kind == "request_started":
            funded.path.with_name("STOP_LIVE").touch()

    with pytest.raises(GatewayError, match="live_killed"):
        Gateway(
            mode="live",
            ledger=funded,
            emit=stop_after_reserve,
            allow_live=True,
            provider_factory=lambda: fake,
        )(context)
    assert fake.calls == 0
    (result,) = [event for event in events if event.kind == "request_finished"]
    assert result.transport_attempted is False and result.accounted_nano == 0
    assert result.accounting_basis == "unsent"


def test_pricing_has_peak_units_and_expiry() -> None:
    _, prices = pricing_for("deepseek-flash", date(2026, 12, 30))
    assert prices.model_dump() == {"cached": 6, "uncached": 300, "output": 1200}
    with pytest.raises(GatewayError, match="pricing_unavailable"):
        pricing_for("deepseek-flash", date(2027, 2, 1))

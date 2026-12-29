"""Check the service using expectations independent of the consumer suite."""

import json
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fixtures.transaction_envelope.regressions import (
    create_missing_transaction_app,
    create_wrong_id_app,
)
from fixtures.transaction_envelope.service import create_v1_app, create_v2_app

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "transaction_envelope"
INTENT = json.loads((FIXTURE / "oracle" / "intent.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("version", "create_app"), [("v1", create_v1_app), ("v2", create_v2_app)])
def test_service_openapi_snapshot(version: str, create_app: Callable[[], FastAPI]) -> None:
    snapshot = json.loads((FIXTURE / "specs" / f"{version}.json").read_text(encoding="utf-8"))
    with TestClient(create_app()) as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
    assert snapshot["openapi"] == "3.1.0"
    assert response.json() == snapshot


def test_v1_intent() -> None:
    with TestClient(create_v1_app()) as client:
        response = client.get("/transactions")
    assert response.status_code == INTENT["status_code"]
    assert response.json() == INTENT["transactions"]


def test_v2_intent() -> None:
    with TestClient(create_v2_app()) as client:
        response = client.get("/transactions")
    assert response.status_code == INTENT["status_code"]
    assert response.json() == {
        "items": INTENT["transactions"],
        "next_cursor": INTENT["next_cursor"],
    }


def test_wrong_id_mutant_changes_only_first_id() -> None:
    expected_items = deepcopy(INTENT["transactions"])
    expected_items[0]["id"] = "settlement-999"
    with TestClient(create_wrong_id_app()) as client:
        response = client.get("/transactions")
    assert response.status_code == INTENT["status_code"]
    assert response.json() == {"items": expected_items, "next_cursor": INTENT["next_cursor"]}


def test_missing_transaction_mutant_removes_only_second_record() -> None:
    with TestClient(create_missing_transaction_app()) as client:
        response = client.get("/transactions")
    assert response.status_code == INTENT["status_code"]
    assert response.json() == {
        "items": INTENT["transactions"][:1],
        "next_cursor": INTENT["next_cursor"],
    }

from fastapi.testclient import TestClient


def test_lists_transactions(client: TestClient) -> None:
    response = client.get("/transactions")
    assert response.status_code == 200
    transactions = response.json()
    assert isinstance(transactions, list), "expected a transaction list"
    assert len(transactions) == 2, "expected two transactions"
    assert [row["id"] for row in transactions] == ["settlement-014", "settlement-027"], (
        "unexpected transaction identities"
    )

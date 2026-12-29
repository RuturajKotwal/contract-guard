"""Two versions of a synthetic transaction feed."""

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict


class Transaction(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    amount_cents: int
    currency: str


class TransactionPage(BaseModel):
    items: list[Transaction]
    next_cursor: str | None


TRANSACTIONS = (
    Transaction(id="settlement-014", amount_cents=2599, currency="EUR"),
    Transaction(id="settlement-027", amount_cents=840, currency="EUR"),
)


def create_app(version: str) -> FastAPI:
    app = FastAPI(title="Settlement Feed", version=version, docs_url=None, redoc_url=None)

    @app.get("/health", operation_id="get_health")
    def get_health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def create_v1_app() -> FastAPI:
    app = create_app("1.0.0")

    @app.get("/transactions", operation_id="list_transactions")
    def list_transactions() -> list[Transaction]:
        return list(TRANSACTIONS)

    return app


def create_v2_app(transactions: tuple[Transaction, ...] = TRANSACTIONS) -> FastAPI:
    app = create_app("2.0.0")

    @app.get("/transactions", operation_id="list_transactions")
    def list_transactions() -> TransactionPage:
        return TransactionPage(items=list(transactions), next_cursor=None)

    return app

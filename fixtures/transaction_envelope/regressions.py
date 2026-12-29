"""Known V2 regressions used by trusted test infrastructure."""

from fastapi import FastAPI

from fixtures.transaction_envelope.service import TRANSACTIONS, Transaction, create_v2_app


def create_wrong_id_app() -> FastAPI:
    first, second = TRANSACTIONS
    wrong_first = Transaction(
        id="settlement-999", amount_cents=first.amount_cents, currency=first.currency
    )
    return create_v2_app((wrong_first, second))


def create_missing_transaction_app() -> FastAPI:
    return create_v2_app(TRANSACTIONS[:1])

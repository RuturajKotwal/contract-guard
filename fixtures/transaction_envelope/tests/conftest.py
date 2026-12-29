import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from fixtures.transaction_envelope.regressions import (
    create_missing_transaction_app,
    create_wrong_id_app,
)
from fixtures.transaction_envelope.service import create_v1_app, create_v2_app

APPS = {
    "v1": create_v1_app,
    "v2": create_v2_app,
    "wrong_id": create_wrong_id_app,
    "missing_transaction": create_missing_transaction_app,
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    variant = os.environ.get("CONTRACTGUARD_FIXTURE_VARIANT", "v1")
    with TestClient(APPS[variant]()) as test_client:
        yield test_client

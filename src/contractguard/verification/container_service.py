"""Run and observe the registered fixture service in its own container."""

import json
import sys
from time import monotonic, sleep

import uvicorn
from httpx2 import ConnectError

from contractguard.verification.container_client import SOCKET, fixture_client
from contractguard.verification.isolation import check_runtime
from fixtures.transaction_envelope.regressions import (
    create_missing_transaction_app,
    create_wrong_id_app,
)
from fixtures.transaction_envelope.service import create_v2_app

APPS = {
    "v2": create_v2_app,
    "wrong_id": create_wrong_id_app,
    "missing_transaction": create_missing_transaction_app,
}


def probe() -> None:
    deadline = monotonic() + 5
    with fixture_client() as client:
        while True:
            try:
                health = client.get("/health")
                break
            except ConnectError:
                if monotonic() >= deadline:
                    raise
                sleep(0.1)
        transactions = client.get("/transactions")
        spec = client.get("/openapi.json")
    print(
        json.dumps(
            {
                "health_status": health.status_code,
                "health_body": health.json(),
                "status": transactions.status_code,
                "body": transactions.json(),
                "spec_status": spec.status_code,
                "spec": spec.json(),
            }
        )
    )


def main() -> None:
    check_runtime(readonly_channel=False)
    variant = sys.argv[1]
    if variant == "probe":
        probe()
    else:
        uvicorn.run(
            APPS[variant](),
            uds=SOCKET,
            lifespan="on",
            access_log=False,
            proxy_headers=False,
            server_header=False,
            log_level="warning",
            timeout_keep_alive=1,
            limit_concurrency=8,
        )


if __name__ == "__main__":
    main()

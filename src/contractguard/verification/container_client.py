"""The only connection exposed to the M2 consumer suite."""

from httpx2 import Client, HTTPTransport

SOCKET = "/channel/fixture.sock"


def fixture_client() -> Client:
    return Client(
        base_url="http://fixture", transport=HTTPTransport(uds=SOCKET), timeout=3, trust_env=False
    )

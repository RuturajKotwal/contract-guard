# ContractGuard

ContractGuard is being built to help maintain Python integration tests through approved API contract changes and verify that repaired tests still catch backend regressions.

M0 provides a synthetic FastAPI fixture, saved OpenAPI 3.1 contracts, two reference patches, independent intent checks, and an offline Pytest smoke matrix.

## Run M0

Use Git, Make, [uv 0.13.5](https://github.com/astral-sh/uv/releases/tag/0.13.5) and CPython 3.12.13. The checks were verified on macOS ARM64. The CI skeleton targets Ubuntu.

```sh
uv python install 3.12.13  # optional if already installed
make sync
make check
make smoke
```

Dependency setup uses public package downloads. Once installed, `UV_OFFLINE=1 make check smoke` uses the locked local environment. The fixture runs in process without opening a listening port. No provider credentials or Docker daemon are required for M0.

## Fixture behavior

`GET /transactions` changes from a JSON array in V1 to a V2 object with `items` and `next_cursor`. Transaction identities and cardinality carry forward. The fixture returns its full seed data with a null cursor. `GET /health` exercises an unrelated endpoint in every run.

| Test input | V1 | Healthy V2 | V2 wrong ID | V2 missing record |
| --- | --- | --- | --- | --- |
| Original suite | Pass | Fails list-shape assertion | — | — |
| Correct reference patch | — | Pass | Fails identity assertion | Fails cardinality assertion |
| Weak reference patch | — | Pass | Passes despite the defect | Fails cardinality assertion |

A dash indicates a combination outside the smoke matrix. Each case runs both consumer tests in a disposable copy. The harness checks the subprocess exit and every test outcome, including the specific failing assertion. A separate set of tests checks the API against an independent intent file and confirms exactly what each mutant changes.

With [oasdiff 1.46.0](https://github.com/oasdiff/oasdiff/releases/tag/v1.46.0), run the dependency compatibility probe from the repository root.

```sh
oasdiff validate fixtures/transaction_envelope/specs/v1.json
oasdiff validate fixtures/transaction_envelope/specs/v2.json
oasdiff breaking --format json --fail-on ERR \
  fixtures/transaction_envelope/specs/v1.json fixtures/transaction_envelope/specs/v2.json
```

The two validation commands succeed. The last command reports `response-body-type-changed` for `GET /transactions` and exits with status 1. Comparing V1 to itself yields `[]` and exit 0.

- [Fixture and reference patches](fixtures/transaction_envelope)
- [Milestone gates](TODO.md) and [verification status](STATUS.md)
- [Architecture](docs/architecture.md), [threat model](docs/threat-model.md) and [decisions](DECISIONS.md)
- [Authoritative product specification](PROJECT.md)

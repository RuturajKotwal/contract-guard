# ContractGuard

ContractGuard analyzes approved API-contract migrations for Python integration suites. M1 validates registered fixture inputs, captures V1 and V2 test evidence, and reports breaking changes and likely test impact.

## Setup and checks

Use Git, Make, curl, shasum, [uv 0.13.5](https://github.com/astral-sh/uv/releases/tag/0.13.5) and CPython 3.12.13.

```sh
uv python install 3.12.13  # optional if already installed
make sync
make tools
UV_OFFLINE=1 make check smoke
```

Setup downloads public dependencies and verifies the archive for oasdiff 1.46.0. The installed binary lives at `artifacts/tools/oasdiff`. Set `OASDIFF` to an existing trusted 1.46.0 executable to use it with Make. Analysis runs locally without provider credentials or a listening port.

## Analyze the registered fixture

```sh
mkdir -p artifacts/m1
UV_OFFLINE=1 make analyze > artifacts/m1/analysis.json
```

The versioned JSON report contains the manifest and input hashes, diff engine version, typed before/after changes and JSON pointers, Pytest exit codes, test counts and failure locations, and impact mappings. The example reaches `awaiting_change_approval`. The updated suite fails at `tests/test_transactions.py::test_lists_transactions`, which directly references the changed `GET /transactions` operation. `GET /health` passes in both versions.

| Disposition | Meaning | Analysis CLI exit |
| --- | --- | --- |
| `awaiting_change_approval` | Breaking findings and observed V2 test failures have direct static associations for review. | 0 |
| `no_change_needed` | Both suites passed and oasdiff reported no breaking findings. | 0 |
| `abstained` | A change is unsupported, the link to a failure is uncertain, or V2 evidence is incomplete. | 1 |
| `baseline_failed` | V1 had test failures or skips. V2 execution is gated on a healthy baseline. | 1 |
| `invalid_input` / `unsupported_input` | The report identifies a registration, validation or supported-input problem. | 1 |
| `infra_error` | A required tool, subprocess or evidence check failed. | 2 |

The input scope is registered OpenAPI 3.1.0 JSON or YAML with internal JSON Pointer references. YAML aliases and anchors, alternate reference dialects, external references, referenced path items, webhooks and callbacks are excluded. Supported change records cover a unique preserving response envelope, a declared endpoint move, and a top-level required JSON request field. Other breaking findings lead to abstention. Direct mappings use literal registered-client calls. Route-template matches are heuristic, and the report lists uncertain or unmapped IDs.

## Independent M0 regression fixture

`GET /transactions` changes from a JSON array to a V2 object with `items` and `next_cursor`. The health route exercises an unrelated endpoint in every run.

| Test input | V1 | Healthy V2 | V2 wrong ID | V2 missing record |
| --- | --- | --- | --- | --- |
| Original suite | Pass | Fails list-shape assertion | — | — |
| Correct reference patch | — | Pass | Fails identity assertion | Fails cardinality assertion |
| Weak reference patch | — | Pass | Passes despite the defect | Fails cardinality assertion |

A dash indicates a combination outside the matrix. Each case runs both consumer tests in a disposable copy. The harness checks the subprocess exit, test inventory and failing assertion. Separate tests check the saved specs, independent intent file and exact mutant behavior.

- [Fixture and reference patches](fixtures/transaction_envelope)
- [Milestone gates](TODO.md) and [verification status](STATUS.md)
- [Architecture](docs/architecture.md), [threat model](docs/threat-model.md) and [decisions](DECISIONS.md)
- [Authoritative product specification](PROJECT.md)

# ContractGuard

ContractGuard analyzes API-contract migrations and verifies deterministic repairs to Python integration tests. The registered transaction fixture demonstrates one response-envelope change and two independent regression checks.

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

## Approve and verify the envelope repair

M2 uses a local Docker Engine with Linux cgroup v2 and the default seccomp profile. Docker Desktop on macOS ARM64 is supported. Set `CONTRACTGUARD_DOCKER_SOCKET` if the local Unix socket is at a different path from the Docker Desktop or system default.

```sh
make runner-image
UV_OFFLINE=1 make verify-smoke
```

Inspect `changes.changes` in the analysis JSON. Use its envelope change ID and provide a reason to authorize that specific revision.

```sh
mkdir -p artifacts/m2
export PYTHONPATH=src OASDIFF=artifacts/tools/oasdiff UV_OFFLINE=1
uv run --locked python -m contractguard approve \
  --analysis artifacts/m1/analysis.json --change-id '<change-id-from-report>' \
  --reason 'Approve the transaction response envelope' > artifacts/m2/approval.json
uv run --locked python -m contractguard verify \
  --approval artifacts/m2/approval.json > artifacts/m2/deterministic.json
```

Verification reruns analysis against the pinned checkout and matches the approval to the current manifest, raw specs and change. The deterministic candidate changes only the JSON access line. The report includes the unified diff and its hash, image and workspace fingerprints, and all gate outcomes. Use `--format markdown` for the table view. A verified result is ready for human review and the diff remains a review artifact.

Use `--reference correct` and `--reference weak` to reproduce the protected M0 cases with the same approval. Both pass the healthy V2 targeted and full suites. The correct patch kills both mutants and verifies. The weak patch loses the ID assertion and the wrong-ID mutant survives, so the verifier rejects it. A submitted local patch can be checked with `--patch`; the same single-file, single-line policy applies.

The verification CLI exits 0 for `verified_candidate` or `no_change_needed`, 1 for `rejected` or `abstained`, and 2 for an infrastructure or input-reading error. Image setup fetches public dependencies. The verification containers run without IP networking.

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

## M3 mock and replay quick start

The existing `analyze`, `approve` and deterministic `verify` commands remain available. After the M2 setup and hash-bound approval, run the mock strategy and optionally save its verified proposal for replay.

```sh
export PYTHONPATH=src OASDIFF=artifacts/tools/oasdiff UV_OFFLINE=1
uv run --locked python -m contractguard run \
  --approval artifacts/m2/approval.json --record-replay
uv run --locked python -m contractguard benchmark --approval artifacts/m2/approval.json
```

The benchmark command is a fixed offline smoke for deterministic, correct mock and weak mock proposals. The model proposes a one-line structured edit and the controller builds the diff for the authorized test. Use `run --mode replay --replay artifacts/runs/<run-id>/replay.json` with a current replay record and the same approval for another independent verification. Pass `--mock-case weak` to see the structural gate reject an edit that removes an assertion.

Inspect a run with `inspect --run-id <run-id>`. To authorize export, use `review --run-id <run-id> --candidate-id <candidate-id> --decision accept --reason '<review reason>'` for a verified candidate, then `export --run-id <run-id>` to emit its unified diff. The review is bound to the stored report and patch hashes.

The DeepSeek adapter defaults to `deepseek-flash` with thinking disabled and requires explicit live authorization. Hosted CI and routine verification use offline modes. The original v1 smoke stopped at the diff-header gate. The separately authorized v2 structured-edit smoke produced a candidate that passed every M2 gate and killed both mutants on the registered fixture. [Budget, pricing, configuration and evidence](docs/llm-configuration.md)

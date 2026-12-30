# Implementation milestones

M0, M1 and M2 are complete. M3 passed the offline gate and the separately authorized structured-edit live smoke for the registered fixture. The original v1 live smoke was rejected at the M2 path gate. Requirement IDs refer to [PROJECT.md](PROJECT.md). Gates require observed evidence.

## M0 — Bootstrap

| Task | Status | Depends on | Requirements | Acceptance |
| --- | --- | --- | --- | --- |
| M0.1 Repository and operating docs | Verified | — | NFR-01, NFR-06 | `git rev-list --all --count` returned 0. Scope, setup, status and decision records are in place. |
| M0.2 Dependency and architecture decisions | Verified | M0.1 | NFR-01, NFR-04, NFR-06 | A fresh native arm64 environment installed the lock and passed `uv pip check`. Native oasdiff validated both OpenAPI 3.1 snapshots and returned the expected breaking and unchanged results. Architecture and evidence boundaries are documented. |
| M0.3 Fixture and protected evidence | Verified | M0.2 | FR-03, FR-08, FR-09 | Eight cases matched expected outcomes. Correct repair kills wrong-ID and missing-record mutants. Weak repair survives wrong ID and still kills missing-record mutant. Six independent snapshot, intent and mutant checks passed. |
| M0.4 Automated checks and CI skeleton | Verified | M0.2, M0.3 | NFR-01, NFR-06 | `make check`, `make smoke` and actionlint passed. The workflow uses a read-only token and has no secret, provider or deploy job. Hosted CI execution remains pending. |

## M1 — Deterministic analysis

| Task | Status | Depends on | Requirements | Acceptance and evidence |
| --- | --- | --- | --- | --- |
| M1.1 Registered inputs and diff | Verified | M0 | FR-01, FR-02, NFR-01 | Pinned manifests and spec checks rejected unsafe, malformed and unsupported inputs. Live oasdiff tests covered JSON/YAML normalization, envelope, declared path rename, required property and an unsupported break. |
| M1.2 Baseline and impact | Verified | M1.1 | FR-03, FR-04, FR-10 | The unchanged suite recorded two V1 passes and one V2 assertion failure. The direct association identified the transaction test. Tests reproduced unchanged, broken-baseline, uncertain, mixed-failure and infrastructure outcomes. |
| M1.3 Analysis report and runtime checks | Verified | M1.1, M1.2 | NFR-01, NFR-02, NFR-06 | `make analyze` emitted schema-versioned JSON. Offline checks passed 60 tests and the independent eight-case M0 matrix. CLI error reports and the pinned Linux ARM64 Docker image smoke passed. Hosted CI remains pending. |

## M2 — Deterministic repair and verification

| Task | Status | Depends on | Requirements | Acceptance and evidence |
| --- | --- | --- | --- | --- |
| M2.1 Approval, rule and patch policy | Verified | M1 | FR-05, FR-06, FR-07 | The generated patch matches the protected correct reference. Missing and stale approvals, path escapes, nonminimal changes, skips and assertion weakening fail closed. |
| M2.2 Isolated execution and evidence gates | Verified | M2.1 | FR-08, FR-09, FR-10, NFR-02, NFR-04 | Both healthy suites passed for the correct and weak references. The correct and generated repairs killed both required mutants. The weak repair missed the wrong ID and was rejected. Docker cases proved read-only mounts, backend mismatch rejection and timeout cleanup. |
| M2.3 Reports and preservation | Verified | M2.1, M2.2 | NFR-01, NFR-06 | CLI JSON and Markdown evidence was generated locally. Dependency and quality checks, 87 host tests, six Docker tests and the independent eight-case M0 smoke passed. The protected M0 fixture and M0/M1 test sources matched Git. |

## M3 — Proposal gateway and offline repair workflow

| Task | Status | Depends on | Requirements | Acceptance and evidence |
| --- | --- | --- | --- | --- |
| M3.1 Gateway and shared verification | Verified | M2 | FR-05–FR-10, NFR-04 | Fresh approval gates a strict proposal. Correct mock and replay verify through M2. A high-confidence weak proposal fails structural policy. |
| M3.2 Budget, transport and telemetry | Verified offline | M3.1 | FR-11, NFR-01, NFR-02, NFR-05, NFR-10 | Simulated requests prove transactional persistence, race handling, pricing bounds, opt-in and stop gates, bounded retries, failure accounting and redaction. |
| M3.3 CLI and evidence | Verified offline | M3.1, M3.2 | FR-11, FR-12, FR-14 | Run, inspect, review, export and single-fixture smoke commands reproduced. 128 host tests, nine Docker tests and the independent eight-case M0 smoke passed with live access disabled. |
| M3.4 Live provider smoke | Executed, patch rejected | M3.3 | NFR-10 | One authorized Flash call returned HTTP 200 and structured usage. The budget settled at an estimated USD 0.0002601. M2 rejected the diff headers before execution. The live stop switch was restored. |
| M3.5 Structured-edit interface | Verified offline | M3.4 | FR-05–FR-11, NFR-04 | Match one exact original line inside the authorized test and generate the diff from trusted scope. Both strategies use M2. Reject invalid edits and incompatible replay versions. Preserve the v1 evidence. All host, regression and Docker checks passed. |
| M3.6 Structured-edit live smoke | Verified | M3.5 | NFR-10 | One authorized Flash call at the prior limits. Schema, exact-line admission and canonical diff passed. All 11 M2 gates passed and both mutants were killed. Peak-rate estimate USD 0.0002169, zero retries and live stop switch restored. |

## Subsequent milestones

| Task | Status | Depends on | Requirements | Acceptance |
| --- | --- | --- | --- | --- |
| M4.1 Independent evaluation | Pending | M3 | FR-13, FR-20, NFR-08 | Freeze independent holdout and compare strategies with reproducible raw counts, masking, latency, failures, budgets and versions. Any false verification blocks release under evaluated scope. |
| M5.1 Control plane and review UI | Pending | M4 | FR-15–FR-17, NFR-03, NFR-07, NFR-09 | Run the private registered-fixture review/export workflow locally and exercise duplicates, stale decisions, leases, restart and runner failures. |
| M6.1 Deployment and operations | Pending | M5 and deployment authorization | FR-18–FR-20, NFR-04, NFR-05 | Verify private auth, readiness, smoke, telemetry, recovery and rollback on the approved target. Report external deployment as pending if it remains blocked. |
| M7.1 Release package | Pending | M6 | FR-20, NFR-09 | A reviewer can reproduce the demo and benchmark and inspect limitations, runbook and portable reports. |

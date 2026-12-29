# Implementation milestones

Only M0 is approved. Requirement IDs refer to [PROJECT.md](PROJECT.md). Every row is required within its milestone. Gates require observed evidence.

## M0 — Bootstrap

| Task | Status | Depends on | Requirements | Acceptance |
| --- | --- | --- | --- | --- |
| M0.1 Repository and operating docs | Verified | — | NFR-01, NFR-06 | `git rev-list --all --count` returned 0. Scope, setup, status and decision records are in place. |
| M0.2 Dependency and architecture decisions | Verified | M0.1 | NFR-01, NFR-04, NFR-06 | A fresh native arm64 environment installed the lock and passed `uv pip check`. Native oasdiff validated both OpenAPI 3.1 snapshots and returned the expected breaking and unchanged results. Architecture and evidence boundaries are documented. |
| M0.3 Fixture and protected evidence | Verified | M0.2 | FR-03, FR-08, FR-09 | Eight cases matched expected outcomes. Correct repair kills wrong-ID and missing-record mutants. Weak repair survives wrong ID and still kills missing-record mutant. Six independent snapshot, intent and mutant checks passed. |
| M0.4 Automated checks and CI skeleton | Verified | M0.2, M0.3 | NFR-01, NFR-06 | `make check`, `make smoke` and actionlint passed. The workflow uses a read-only token and has no secret, provider or deploy job. Hosted CI execution remains pending. |

## Subsequent milestones

| Task | Status | Depends on | Requirements | Acceptance |
| --- | --- | --- | --- | --- |
| M1.1 Registered inputs and diff | Pending | M0 | FR-01, FR-02, NFR-01 | Pinned manifests and local spec validation reject unsafe, malformed and unsupported inputs. Emit stable typed records with pointers for covered changes. |
| M1.2 Baseline and impact | Pending | M1.1 | FR-03, FR-04, FR-10 | Record exits, counts, failures and durations for V1/V2. Match known affected tests, label uncertainty, classify unchanged inputs and block on a broken baseline. |
| M2.1 Approval, rule and patch policy | Pending | M1 | FR-05, FR-06, FR-07 | Only approved scope can produce a candidate. Reject prohibited path, protected-file, assertion weakening and skip cases. |
| M2.2 Isolated execution and evidence gates | Pending | M2.1 | FR-08, FR-09, FR-10, NFR-02, NFR-04 | Prove runner isolation, bounded execution and cleanup. Reference repair passes all gates. Weak, regression, timeout and missing-evidence cases fail closed. |
| M3.1 Bounded provider and offline CLI | Pending | M2 | FR-06, FR-10–FR-12, FR-14, NFR-05, NFR-10 | Reproduce offline analysis, verification, inspect, review and export. Test malformed output, timeouts and budget limits with a mock. Live execution requires budget authorization. |
| M4.1 Independent evaluation | Pending | M3 | FR-13, FR-20, NFR-08 | Freeze independent holdout and compare strategies with reproducible raw counts, masking, latency, failures, budgets and versions. Any false verification blocks release under evaluated scope. |
| M5.1 Control plane and review UI | Pending | M4 | FR-15–FR-17, NFR-03, NFR-07, NFR-09 | Run the private registered-fixture review/export workflow locally and exercise duplicates, stale decisions, leases, restart and runner failures. |
| M6.1 Deployment and operations | Pending | M5 and deployment authorization | FR-18–FR-20, NFR-04, NFR-05 | Verify private auth, readiness, smoke, telemetry, recovery and rollback on the approved target. Report external deployment as pending if it remains blocked. |
| M7.1 Release package | Pending | M6 | FR-20, NFR-09 | A reviewer can reproduce the demo and benchmark and inspect limitations, runbook and portable reports. |

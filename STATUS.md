# Status

- **Milestone** M1 deterministic analysis complete. The M0 specs, service, consumer tests, reference patches, mutants and oracle were preserved.
- **Analysis result** oasdiff 1.46.0 reported one response-envelope change for `GET /transactions`. V1 passed both tests. V2 failed only `tests/test_transactions.py::test_lists_transactions`, which mapped directly to the change. The disposition was `awaiting_change_approval`.
- **Verification** Fresh locked macOS ARM64 environment. Dependency compatibility, lock, lint, formatting, strict mypy and 60 tests passed. The separate M0 smoke passed all eight cases. Workflow validation, installer syntax and positive/negative JSON report checks passed.
- **Docker runtime** Passed on Docker Desktop 29.10.2 with the pinned Linux ARM64 Python 3.12.13 image, non-root UID, read-only root, loopback only active, no IPv4 routes, no effective capabilities and no new privileges.
- **Evidence** Git-ignored outputs in `artifacts/m1/` include `analysis.json`, `verification.log`, `docker-arm64.log` and CLI error reports.
- **Pending** Hosted CI execution and the M2 candidate isolation and verification gates. M1 supports registered fixtures and static impact evidence.
- **Next milestone** M2, pending approval. Add change authorization, constrained patch policy, an isolated verification runner and independently enforced mutation gates.

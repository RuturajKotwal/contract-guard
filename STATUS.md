# Status

- **Milestone** M0 bootstrap complete. The repository has an independent zero-commit history.
- **Verification** Fresh Darwin arm64 virtual environment from the lock. `make sync` and `uv pip check` passed. `make check` passed lock validation, lint, format, mypy and 14 tests. `make smoke` passed all eight matrix cases. No tests were skipped. Actionlint 1.7.12 validated the workflow locally.
- **Compatibility** Native oasdiff 1.46.0 validated both OpenAPI 3.1 snapshots. Breaking and identical-spec probes gave the expected JSON and exits 1 and 0, respectively. The prospective official Python base image advertises Linux arm64 and amd64.
- **Evidence** Local logs and probe JSON are in `artifacts/m0/` and are Git-ignored.
- **Pending** Hosted CI has not run. The local Docker daemon was unavailable, so container runtime verification remains pending for M2. The M0 smoke is a single development fixture.
- **Next milestone** M1, pending approval. Validate registered manifests and specs, implement the pinned diff adapter, record V1/V2 baseline outcomes and map changes to tests with explicit uncertainty.

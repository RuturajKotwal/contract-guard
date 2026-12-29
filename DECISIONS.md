# Architecture decisions

## ADR 001 — Python toolchain and fixture scope

**Accepted for M0.** Use CPython 3.12.13 and uv 0.13.5 with exact dependency versions and a hash-bearing universal lock. FastAPI and Pydantic define the two fixture API versions. Pytest and the FastAPI/Starlette TestClient execute in-process HTTP checks. HTTPX2 supplies the current Starlette transport. Ruff handles linting and formatting, and mypy checks the Python sources in strict mode. Keep these dependencies in the development group until the engine has runtime requirements.

The fixture covers one approved representation change, the response from `GET /transactions` changing from an array to an envelope. Stable IDs, order, record count, amounts and currency define the intent. The consumer suite covers status, shape, count and identity. The independent oracle additionally checks full contents and cursor metadata. Wrong-ID and missing-record mutants are individually checked. The M0 smoke matrix is development coverage for one case. M4 owns the versioned benchmark and independent holdout.

Direct Python development dependencies use MIT licenses, with HTTPX2 under BSD-3-Clause and MIT. Installed transitive dependencies use MIT, BSD, Apache-2.0 and PSF-2.0 licenses, with pathspec under MPL 2.0. Dependencies are installed from published releases. Recheck redistribution notices when packaging images. [FastAPI release notes](https://fastapi.tiangolo.com/release-notes/), [Starlette TestClient](https://starlette.dev/testclient/), [HTTPX2 metadata](https://pypi.org/project/httpx2/), [uv locking](https://docs.astral.sh/uv/concepts/projects/sync/), [Pytest exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html), [Ruff configuration](https://docs.astral.sh/ruff/configuration/), [mypy configuration](https://mypy.readthedocs.io/en/stable/config_file.html).

## ADR 002 — Saved OpenAPI 3.1 JSON and an oasdiff adapter

**Accepted as the M1 starting contract.** Pin the compatibility probe to the oasdiff 1.46.0 local CLI. Keep an adapter between upstream output and internal typed records. M0 commits OpenAPI 3.1.0 JSON snapshots and asserts exact equality with the running service's specs. The probe validated both snapshots and classified the V2 change as `response-body-type-changed` on `GET /transactions` with `--fail-on ERR`. Identical input produced an empty JSON array and success. The native Darwin arm64 slice ran successfully.

The OpenAPI difference identifies an incompatible body type. Approval of the envelope mapping and preservation of business intent require separate evidence. Derive canonical IDs and JSON pointers in the adapter from normalized input. Treat engine findings and fingerprints as upstream evidence. M1 must validate the JSON schema and the complete combination of exit, parse and finding outcomes before interpreting a diff. The probe establishes coverage for the sample only. [OpenAPI 3.1.0](https://spec.openapis.org/oas/v3.1.0.html), [oasdiff CLI](https://www.oasdiff.com/docs/getting-started), [oasdiff 1.46.0 release](https://github.com/oasdiff/oasdiff/releases/tag/v1.46.0), [Apache-2.0 license](https://github.com/oasdiff/oasdiff/blob/v1.46.0/LICENSE).

## ADR 003 — Trusted bootstrap checks and runner boundary

**Accepted design.** Use temporary, per-case Pytest workspaces to exercise only the two trusted reference patches in M0. Separate the independent service oracle from the candidate test invocation. Neither a test subprocess nor an in-process ASGI client forms an isolation boundary for generated code. In M2, adopt a Linux container runner for controlled fixtures. Run candidate and fixture service in separate execution contexts with only the required per-run fixture connection, no external egress and trusted evidence capture. Prove the controls before accepting any generated code.

The native arm64 host is the M0 development path. The manifest for the prospective `python:3.12.13-slim-bookworm` base advertises Linux arm64 and amd64. Select a pinned base digest and run the actual image and isolation checks when building the M2 runner. [Official Python image](https://hub.docker.com/_/docker_/python), [Docker runtime controls](https://docs.docker.com/reference/cli/docker/container/run/).

## Specification review for M1 and later

| Issue | Interpretation and dependency |
| --- | --- |
| Section 4 describes the full P0 slice, while Section 13 sequences the gate across M0–M3. | The M0 matrix must show the weak patch masking a real regression. Product rejection, the isolated runner and a verified-candidate disposition are M2 deliverables. The complete CLI is M3. |
| Section 8 sketches manifest change IDs while FR-02 requires canonical IDs. | A manifest may declare approved intent, but M1 must bind it to a canonical change record. An oasdiff rule ID can occur across many operations and is unsuitable by itself as a change ID. |
| P0 lists JSON and YAML and several change categories, while the first fixture uses one JSON envelope change. | M1 must define and test the input dialect, size and reference limits plus each additional category before declaring support. YAML parser limits and external reference denial are dependencies of accepting untrusted specs. |
| A green suite against V2, even with matching snapshots, leaves business intent unresolved. | M2 must require the independent oracle and candidate-specific mutant kills. Ambiguous changes need trusted intent or abstention. |
| The M3 table lists a live run in its gate while its detail requires budget approval. | The offline and mock gates remain independently reproducible. Live-provider evidence stays pending until budget approval and execution. |
| Early CI smoke and the M4 benchmark use different evidence. | Run the fixed M0 development matrix in CI. Keep future holdout oracles and labels outside repair and routine smoke. |

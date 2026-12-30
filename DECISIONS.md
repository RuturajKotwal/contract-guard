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

## ADR 004 — Registered M1 input and diff boundaries

**Accepted for M1.** Register the transaction fixture by ID. Pin raw specs, execution files and oracle with SHA-256, and pin the expected Pytest node IDs. Load OpenAPI 3.1.0 JSON and a JSON-compatible subset of YAML with PyYAML 6.0.5. Reject duplicates, alias expansion, external references, alternate reference dialects and unsupported operation structures before the CLI. The adapter stages normalized JSON, calls the pinned validator and invokes breaking-change checks with `--fail-on WARN`. It also disables `--allow-external-refs` explicitly. The pinned binary defaults that flag to true. Use explicit empty configuration and disable remote fetch and publishing. [oasdiff CLI](https://www.oasdiff.com/docs/getting-started), [pinned release](https://github.com/oasdiff/oasdiff/releases/tag/v1.46.0), [PyYAML documentation](https://pyyaml.org/wiki/PyYAMLDocumentation).

Changes cover equivalent array schemas wrapped in one required field, explicitly declared operation moves, and top-level JSON request requirements. A rule finding alone supplies neither an envelope field nor a rename mapping. Canonical IDs use typed scope, pointers and before/after values. Unsupported findings retain their rule ID and rationale. Exact spec digests and the engine version are part of the change-set identity. A green run with no breaking findings describes the registered suite and diff coverage.

## ADR 005 — M1 execution and dispositions

**Accepted for M1.** Run the original tests via a fixed Pytest subprocess in a fresh workspace for each service version. Pin test inventory and reconcile native node IDs, exits and phase outcomes. Keep bounded stdout/stderr and concise failure evidence inline in the versioned report. The temporary workspace carries no oracle or patch file. A baseline failure blocks further analysis execution. M1 reports static impact and uncertainty for human review, and leaves candidate verification to M2.

The official Python 3.12.13 slim-bookworm Linux ARM64 image was run locally by digest `sha256:3f9c7f75b916e8279e24136d7a57769aba9e193715be52570417698c52d6eed0` on Docker Desktop 29.10.2. The smoke confirmed ARM64, non-root UID, read-only root, loopback as the sole active interface, no IPv4 routes, no effective capabilities and no new privileges. This verifies the base runtime. Dedicated candidate/fixture isolation and its negative tests remain M2 work.

## ADR 006 — Bind local approval and admit a single source edit

**Accepted for M2.** Store an explicit change ID and reason with the fixture ID, raw V1/V2 spec digests, manifest digest and canonical change-set ID. The manifest binds the executable and oracle file digests. Reanalyze before proposing and recheck the loaded fixture revision. Local approval files express the operator's decision. Authentication and review-state persistence belong to later milestones.

Support the registered transaction-envelope case with one directly affected test. The rule derives the JSON access line from that test and the supported change. The patch can contain one exact-context hunk for the allowlisted file and one removed and added line. Reconstructed bytes must equal the deterministic rewrite. This preserves assertions, collection, fixtures and mocks. A rejected submitted patch stops before execution. The digest-pinned M0 weak reference may run diagnostically under the same runtime controls after the structural gate records failure.

## ADR 007 — Separate network-disabled service and suite containers

**Accepted for M2.** Use a local Docker Engine, a digest-pinned Python base and hash-locked fixture dependencies including Uvicorn 0.58.0. Bind the runner image to the lock and recipe and report the immutable local image ID. Each service runs on a Unix socket in an ephemeral volume. Each suite container receives a read-only view of that volume and its own read-only test payload. Both use the none network driver. The trusted controller observes the service before each variant's tests and applies the independent oracle outside Docker. Only the required assertion in the candidate's targeted test counts as a mutant kill.

Use cgroup v2 for resource enforcement, runtime checks for seccomp and non-root privileges, bounded stdout and stderr, and explicit removal of per-attempt containers and volumes. Verification uses one attempt. Require healthy baseline, all policy and runtime gates, both healthy suites, the independent V2 intent and both candidate mutation kills. Missing evidence, a timeout or cleanup failure blocks verification. [Docker network driver](https://docs.docker.com/engine/network/drivers/none/), [Docker runtime controls](https://docs.docker.com/reference/cli/docker/container/run/), [Docker volumes](https://docs.docker.com/engine/storage/volumes/), [Uvicorn Unix socket settings](https://uvicorn.dev/settings/#socket-binding).

## ADR 008 — A proposal-only gateway with the unchanged M2 policy

**Accepted for M3.** Call a provider-independent gateway after fresh contract approval and matching V2 failure evidence. Restrict its context to the reviewed synthetic consumer test, a typed envelope summary and the normalized V2 failure. Use DeepSeek Chat Completions JSON mode via the existing curl executable and validate the response independently, including finish reason, exact schema and authority. The trusted controller sends the key/body via stdin and enforces a process deadline. Mock is the default, with a sanitized replay format bound to the model, prompt and input context. DeepSeek output gets no tool or orchestration authority. [Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) · [JSON mode](https://api-docs.deepseek.com/guides/json_mode/) · [curl options](https://curl.se/docs/manpage.html)

Rejected provider text can contain sensitive or unrelated content and is excluded from evidence. Keep only the canonical diff admitted by the exact M2 structural rule. Preserve M2's separate digest-pinned weak-reference diagnostic. A weak provider proposal may pass schema validation and still fail structural policy before isolation. Use explicit local review for export. The report and candidate hashes detect stale decisions within the trusted local workspace.

## ADR 009 — Account for peak exposure before sending

**Accepted for M3.** Reserve integer nanodollars using the documented peak rates and configured token ceilings. Initialize the SQLite ledger explicitly and freeze shared budget ceilings there. Use an immediate transaction for the lifetime, UTC day, repair, attempt and concurrency checks and the reservation. Reconcile from consistent provider usage at the same peak rates. Preserve ambiguous exposure, block unpriced usage, and retain an unresolved pending slot after abrupt termination. Bounded retries apply only to selected transient HTTP statuses, within a new reservation. The live flag, environment and shared stop file guard transport. Verification artifacts and optional replay files stay local. [Official pricing](https://api-docs.deepseek.com/quick_start/pricing/) · [Configuration](docs/llm-configuration.md).

The authorized 2026-12-30 smoke used one attempt. Reconciliation used returned token counts, and the patch policy independently rejected the proposal at the exact diff-header check. The estimate and rejection are stored together so that successful transport and proposal verification can be counted separately. [Live smoke evidence](artifacts/m3/live-smoke/outcome.json)

## ADR 010 — Build the patch from an exact, structured line edit

**Accepted for the M3 refinement.** The original live smoke returned a schema-valid proposal whose diff headers failed the exact authorized-path check. Prompt `envelope-edit-v2` and response schema `2` now require a change ID, one original line and one replacement line. Optional confidence remains advisory. The controller checks the change ID against fresh approval and analysis, matches the original line exactly in the pinned file, and requires one occurrence inside the authorized test. Both lines are limited to 256 UTF-8 bytes and exclude line endings. The controller supplies the approved path to the existing diff builder and uses the replacement verbatim.

The generated diff goes through the same M2 parser, exact structural comparison, isolation, healthy suites, independent intent and mutation gates. The deterministic strategy independently generates its own patch. The structured interface trades multi-line flexibility for an unambiguous single edit. Repeated lines, whitespace mismatches and broader changes fail closed. The supported category remains the registered response-envelope migration.

Telemetry labels the prompt and response versions. Replay format 2 retains only the verified structured edit and its bound context. Replay format 1 is explicitly rejected as an input. Historical v1 reports and the original live-smoke artifacts remain readable and intact.

The separately authorized v2 smoke admitted one structured edit, built the canonical diff and verified it through all 11 M2 gates. Both mutants were killed. The ledger settled at a peak-rate estimate of USD 0.0002169 and the stop switch was restored. These two smoke outcomes document one fixture and one call per interface. [V2 live evidence](artifacts/m3/structured-edit/live-smoke/outcome.json)

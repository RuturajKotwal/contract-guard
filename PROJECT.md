# ContractGuard
## AI-assisted API contract migration and regression verification

**Project blueprint and implementation contract — v0.3 — fresh implementation, rapid engineering delivery**  
**Original date:** 23 December 2026  
**Revision:** v0.3 — 26 December 2026; supersedes v0.2  
**Project owner:** Ruturaj Jayant Kotwal  
**Status:** Proposed; no features in this document should be represented as implemented until verified.  
**Working name:** ContractGuard (not a trademark or product-availability claim).

---

## 1. Executive summary

ContractGuard is a developer-facing tool that helps engineering teams adapt Python integration tests to intentional, approved changes in REST API contracts **without silently weakening the tests or masking genuine backend regressions**.

It takes an old OpenAPI specification, a new specification, a controlled Python/Pytest project and test evidence. It identifies breaking changes, determines which tests are potentially affected, proposes narrowly scoped test patches, and verifies those patches against independent evidence. A reviewer can inspect the changes, verification outcomes, costs and reasons for abstention before accepting a candidate patch.

ContractGuard extends the owner's master's thesis, *Agentic Orchestration for Self-Healing Test Suites*, into a practical engineering application. The original thesis investigated whether single-agent and multi-agent LLM workflows can repair integration tests after API contract changes. ContractGuard is a **new repository, built from an empty directory**, not a fork, refactor or port of that code. It retains the research question while introducing the missing product and safety layers: deterministic change detection, explicit impact analysis, constrained patch generation, stronger semantic validation, isolation, persistent evidence, and a human review gate.

**Core promise:** turn an approved API contract change into a small, explainable, independently tested candidate repair — or refuse to propose one when correctness cannot be established.

**Non-promise:** ContractGuard does not guarantee semantic correctness for arbitrary software; it does not automatically repair production implementations, approve changes, eliminate the need for developers, or provide regulatory certification.

### Delivery objective

Ship an end-to-end, independently verified repair workflow first, then a deployed and observable full-stack product. Codex may implement approved milestones autonomously, run tests, diagnose failures and document decisions. There are no mandatory tutorials, manual coding exercises, teach-backs or learning checkpoints. The owner studies independently; engineering evidence and explicit scope boundaries determine completion.

### Success in one sentence

A developer should be able to run ContractGuard on a reproducible example of an intentional API migration, inspect a minimal candidate test patch and independently generated evidence that the revised test still catches the intended failure, then explicitly approve or reject the patch.

---

## 2. Motivation, industry context and value

### 2.1 The problem

REST APIs evolve. Teams rename fields, introduce pagination, change types, add mandatory headers or request fields, and alter endpoint paths. Consumers and integration tests must adapt. A failed test in a CI pipeline is not self-explanatory: it may be an outdated test, an unintended backend regression, an environment issue, an unsupported change, or a mixture of these.

Typical workflow:

1. CI detects a failing integration test.
2. A developer finds the relevant API change and reads its specification.
3. The developer investigates stack traces and fixtures.
4. They amend the test without changing its intended behavior.
5. They rerun tests and request review.
6. Reviewers assess whether the change merely makes CI green or genuinely preserves coverage.

The investigation and review effort grows when APIs have multiple consumers and when regulated or mission-critical organizations need traceability.

### 2.2 Why existing approaches alone are insufficient

- OpenAPI diff tools can detect breaking changes, but a contract difference alone does not establish which test must change or whether a repair is safe.
- Contract testing tools are valuable preventive controls; they do not inherently repair all existing integration tests after an approved intentional change.
- General coding agents can generate plausible patches, but a green test suite alone is insufficient proof that meaningful regression checks remain.
- Manual repairs can be appropriate, but are repetitive for simple, systematic contract changes.

ContractGuard should integrate mature third-party tools where justified rather than duplicate them. Use a mature deterministic OpenAPI diff engine (initial candidate: oasdiff) behind an adapter; verify its compatibility with the chosen specification version and supported changes. Evaluate a deterministic repair baseline before adding AI; this establishes whether AI adds incremental value.

Potential competitive substitutes include coding assistants, API diff tools, contract testing frameworks and existing test automation products. The proposed differentiation is a **verified repair workflow**, not a claim that AI test repair has never been attempted.

### 2.3 Why the owner is well positioned

- Previous production experience migrating Java API endpoints to AWS Lambda and working with a multi-tenant SaaS CRM.
- Financial reference-data and format migration exposure at Deutsche Bank.
- Master's thesis with a FastAPI/Pytest benchmark, LLM repair workflows, empirical results and bounded retries.
- Previous full-stack test analytics dashboard experience; the new dashboard must nevertheless be designed and implemented independently.
- Existing experience with FastAPI, React/Vue, PostgreSQL, Docker, CI/CD and LLM structured outputs.

### 2.4 Intended users and beneficiaries

| Persona | Pain | Desired outcome |
|---|---|---|
| Backend engineer | Repetitive test maintenance after intentional API changes | Quickly identify and update affected tests |
| QA / software development engineer in test | Risk that rewritten tests lose coverage | Review verification evidence and regression checks |
| Platform engineer | Inconsistent CI remediation across teams | Reproducible, bounded workflow and standard reports |
| Engineering lead | Review overhead and poor traceability | Understand what changed, who approved it and what remains uncertain |

Initial adoption target: developers maintaining Python/Pytest REST integration suites. Do not start with general-purpose enterprise integrations or every test framework.

### 2.5 Industry rationale and boundaries

Financial services, insurance, B2B SaaS, supply-chain integration and other enterprise software environments are plausible use cases. BaFin's DORA guidance discusses controlled assessment, testing, approval and verification of ICT changes; this supports the relevance of auditable change workflows in finance, but ContractGuard is not a DORA compliance solution. Validate actual willingness to adopt through interviews with developers and QA engineers.

### 2.6 Hypothesized user value

- Reduced mechanical work identifying changed endpoints and test locations.
- Fewer unreviewed or overbroad test changes.
- Clearer failure explanations and review evidence.
- Consistent records of inputs, proposed changes, verification, decisions and uncertainty.
- Repeatable cost and reliability comparisons across repair strategies.

Measure the first three with benchmark cases and a small developer usability study. Do not claim time or cost savings before measuring them.

---

## 3. Relationship to the thesis — research continuity, no code reuse

### 3.1 Historical context

Original thesis: *Agentic Orchestration for Self-Healing Test Suites*.

The thesis compared a single-agent repair loop with a LangGraph planner/coder/reviewer workflow. The reviewer executed Pytest. Results reported in the thesis show model-dependent benefits and costs rather than a universal multi-agent advantage.

The previously reported GPT-4.1 success rate improved from 93.3% to 100%, while GPT-4o-mini declined from 100% to 73.3% under the compared multi-agent configuration. These rates are limited to that experimental design; they must not be presented as ContractGuard results or general model guarantees. The new benchmark will be independent and versioned.

The old thesis repository and dashboard remain intact as historical portfolio artifacts. The thesis PDF, reported findings and high-level problem framing may be referenced for motivation. They are NOT implementation specifications or starter code.

### 3.2 The most important thesis limitation to address

A generated test that passes against the updated backend may be incorrect. For example, an agent can replace a meaningful assertion with a trivial one, remove a negative case, change a fixture so a different branch is exercised, skip a test, or accept a changed behavior that was never approved.

The original publicly inspected reviewer checked the outcome of targeted Pytest execution. Prompting the model to preserve semantics is helpful, but not an independent proof of intent preservation.

ContractGuard expands success from **"the targeted test passed"** to **"the candidate patch passed multiple evidence gates for the supported, explicitly specified migration."**

### 3.3 Independent implementation policy (mandatory)

| Asset | New repository policy |
|---|---|
| Thesis FastAPI v1/v2 services, specifications and Pytest fixtures | Do not copy. Create new service code, contracts, test cases and independent oracles. |
| Baseline and multi-agent drivers | Do not read for implementation or port. Design new strategy interfaces from first principles. |
| Original experiments, CSVs, plots and thesis PDF | Preserve in original repository. Cite reported findings for historical context, not as new benchmark data. |
| Old dashboard, evaluation lab or other personal projects | No copying, cloning, importing, porting or code extraction; build new UI, models, orchestration and CI from scratch. |
| Third-party packages and official documentation | Allowed; study inputs, outputs, limitations and license. Use standard libraries rather than reinventing everything. |
| New benchmarks, reports and documentation | Author independently in the new repository; record all assumptions and new results. |

Create a new Git repository, initialized from an empty directory, with independent history and no submodule or dependency pointing to any old personal repository. Do not fork either repository or browse old source files to generate a reimplementation. If conceptual research context is needed, consult the thesis text only. No old prompts, tests, sample data, frontend components, pipeline definitions or generated reports should be imported.

This is a fresh independent implementation, not a formal legal clean-room process. New code may use normal open-source dependencies and official examples with attribution when appropriate.

---

## 4. Product scope and non-goals

### 4.1 MVP (P0) — a locally runnable verified repair pipeline

- Accept two saved OpenAPI JSON/YAML specifications and a known local fixture project.
- Validate and normalize inputs; reject unsupported or malformed specs.
- Detect and classify backward-incompatible changes using a deterministic adapter.
- Identify potentially affected Pytest test functions; report uncertain mapping.
- Run the existing suite against the baseline and updated service without changing files.
- Propose a constrained patch only for an explicitly approved contract change.
- Support deterministic rules for simple transformations and one LLM strategy.
- Apply patches only to a disposable candidate workspace.
- Run independent intent and regression checks, the targeted tests and the full suite.
- Categorize result as verified candidate, rejected, abstained, infrastructure failure or no change needed.
- Produce machine-readable JSON and readable Markdown reports; retain artifact hashes and timings.
- Require explicit human acceptance; default output is a patch, not a merge.
- Ship a CLI, benchmark fixtures, automated test suite and Docker-based development instructions.

The MVP must deliver a real core workflow **before** building a dashboard. The first vertical slice uses a newly authored FastAPI V1/V2 fixture, a known valid patch, and a weak patch that must be rejected. It is fully reproducible offline. Section 13 specifies ordered delivery gates.

### 4.2 P1 — portfolio release (deployed, observable full-stack product)

- FastAPI control plane around the validated core engine.
- PostgreSQL persistence for change sets, runs, candidates, checks and decisions.
- A simple background worker with durable job state; Redis optional if justified.
- React/TypeScript web UI with run creation from registered demo fixtures; not arbitrary uploaded repositories.
- Contract change list, impact evidence, patch diff, verification outcomes and human review.
- GitHub Actions example for trusted repositories that publishes a report artifact without automatic merge.
- Compare deterministic and single-agent strategies under a frozen benchmark; optional multi-agent extension is not a release blocker.
- Containerized private deployment, authenticated review/export endpoints, automated smoke checks, operational monitoring, structured logs and traces, benchmark report and demo. See Sections 7, 13 and 19–20.

### 4.3 P2 — beyond MVP, only after evidence

- GitHub App or PR-comment workflow with scoped credentials and safe provenance.
- Additional languages/frameworks, Pact-style consumer contracts and SDK migration.
- Larger corpus of real-world labeled API migrations, if licensing and ground truth permit.
- Self-hosted or local LLM routing, policy-controlled providers and cost optimization.
- Enterprise OIDC, role-based access, tenant isolation and retention policies.
- Advanced telemetry pipelines, signed evidence, multi-region or enterprise-scale deployment automation.
- Explicit support for OpenAPI variants and richer test discovery.

### 4.4 Non-goals

- Reusing, porting, forking or importing earlier thesis, dashboard or evaluation project code.
- Automatically fixing production application code or editing the new OpenAPI specification.
- Generating test expectations solely from current observed buggy behavior.
- Universal AST understanding or complete test impact analysis.
- Arbitrary repository execution, multi-tenant SaaS or broad cloud infrastructure at MVP.
- Training or fine-tuning frontier/local language models.
- Automatic application of generated repair patches to source repositories, merge or downstream production deployment. ContractGuard itself may be deployed via an approved CI/CD pipeline.
- A general chatbot or autonomous software engineering agent.
- Replacing developers, QA, existing contract testing tools or compliance processes.

---

## 5. Primary user journey

1. **Register a fixture:** old service, new service, old spec, new spec, integration test suite and independent intent oracle. The fixture manifest pins files, versions and expected intentional changes.
2. **Analyze:** validate specs and compute deterministic change records. Run the untouched suite against V1 and V2. Show failure evidence and candidate impact mappings.
3. **Authorize:** select the deliberate contract change(s) to adapt. Unapproved or ambiguous changes are not eligible for patching.
4. **Propose:** generate a minimal candidate patch scoped to an approved test path and change IDs.
5. **Verify:** apply in an ephemeral workspace. Run structural rules, targeted and full-suite tests, independent semantic expectations, and seeded regression checks.
6. **Review:** inspect the before/after diff, test outcomes, matched contract changes, warnings and limitations.
7. **Decide:** explicitly accept candidate for export or reject it. Acceptance does not by itself merge anything.
8. **Export:** unified diff, verification report, evidence manifest and optional CI artifact.

If a previous baseline already failed, a dependency is unavailable, the contract change is ambiguous, or the verifier cannot determine whether intent was preserved, the system must not silently call it a successful repair.

### Example: approved response-envelope migration

Old contract: GET /transactions returns a JSON array. New contract: GET /transactions returns an object containing an items array and pagination metadata.

Original test:

```python
response = client.get("/transactions")
assert response.status_code == 200
transactions = response.json()
assert len(transactions) == 2
assert transactions[0]["id"] == "tx-001"
```

Candidate:

```python
response = client.get("/transactions")
assert response.status_code == 200
transactions = response.json()["items"]
assert len(transactions) == 2
assert transactions[0]["id"] == "tx-001"
```

The adapted access path is permitted; cardinality, identity and status expectations remain. A deliberately broken backend returning a wrong identifier must still cause the amended test to fail. A patch deleting the identity assertion must be rejected even if the remaining test passes.

If a new specification changes the expected business outcome (rather than representation), a trusted revised intent oracle or explicit human decision is required. The LLM must not invent that outcome.

---

## 6. Functional requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| FR-01 | Register and validate pinned input manifest and specs | Valid fixture loads; malformed, missing or unsupported inputs fail with explicit reasons |
| FR-02 | Generate typed, stable change records | Known examples produce expected IDs, categories, JSON pointers and before/after values |
| FR-03 | Capture clean baseline and updated-service failures | Logs, test counts and exits retained; baseline failure blocks repair |
| FR-04 | Map changes to potentially affected tests | Known affected tests found; uncertain mappings labeled; no unsupported false claim of completeness |
| FR-05 | Require explicit approved changes | Unapproved change cannot authorize patch generation |
| FR-06 | Generate constrained candidate patches | Valid schema; patch applies only to allowed test files in a disposable workspace |
| FR-07 | Enforce deterministic patch safety policy | Attempts to edit application code, skip tests, delete disallowed assertions or change protected files fail |
| FR-08 | Execute targeted and full-suite tests independently | Exit code, counts, failure details and duration recorded |
| FR-09 | Check independent intent and seeded regressions | Approved candidate passes expected behavior and kills required targeted mutants; invalid candidate rejected |
| FR-10 | Apply fail-closed result classification | Missing evidence, timeouts, ambiguity, or invalid results cannot lead to verified status |
| FR-11 | Record versioned, append-only evidence records | Run ID, inputs, model settings, outcome, cost and artifact hashes discoverable |
| FR-12 | Provide explicit review and export | No original repo modifications without deliberate external apply step |
| FR-13 | Compare strategies under common benchmark | Same cases and acceptance oracles; budgets, failures and variance reported |
| FR-14 | Expose CLI and demo | A new developer can execute the offline baseline demo from documentation |
| FR-15 (P1) | Persist and browse runs via API/UI | End-to-end create, inspect, review and export workflow; transition and auth assumptions documented |
| FR-16 (P1) | Run jobs asynchronously with durable state | Duplicate submit returns same run; interrupted jobs cannot become verified; worker restart and lease expiry tested |
| FR-17 (P1) | Enforce private access and reviewer authorization | Unauthenticated/unauthorized requests denied; stale approvals rejected; no arbitrary repository uploads |
| FR-18 (P1) | Deploy reproducibly | Clean Compose deployment, migrations, healthchecks, controlled demo and rollback procedure verified |
| FR-19 (P1) | Instrument operations | Correlated logs, stage traces, queue and worker metrics, provider usage, failed-check reasons; monitoring smoke test |
| FR-20 (P1) | Publish evaluation and operational documentation | Versioned benchmark results, threat model, architecture, runbook, demo and limitations |

---

## 7. System architecture

### 7.1 Logical architecture

```mermaid
flowchart TD
  A[Fixture manifest: spec V1/V2, tests, app versions, oracle] --> B[Input validation and fingerprinting]
  B --> C[Deterministic contract diff]
  B --> D[Baseline and V2 test execution]
  C --> E[Impact analysis]
  D --> E
  E --> F{Approved change and sufficient evidence?}
  F -- No --> X[Abstain / report regression or infra error]
  F -- Yes --> G[Repair strategy: rules or LLM]
  G --> H[Structured patch validation]
  H --> I[Disposable verification workspace]
  I --> J[Targeted + full suite + intent + mutation checks]
  J --> K{All required gates pass?}
  K -- No --> L[Reject or bounded retry]
  L --> G
  K -- Yes --> M[Verified candidate awaiting review]
  M --> N[Human accept/reject]
  N --> O[Patch and evidence export]
  X --> P[Run evidence store]
  J --> P
  O --> P
```

The orchestration loop must have an explicit terminal path after the configured attempt, time or token budget is exhausted. Not every failure should retry.

### 7.2 Components and contracts

| Component | Input | Output | Boundary |
|---|---|---|---|
| Spec loader | Manifest, V1/V2 specs | Normalized specs + hashes | No remote references by default; bounded sizes |
| Diff adapter | Normalized specs | ChangeSet | Adapter around mature diff tool; no LLM |
| Baseline runner | Pinned fixture versions | ExecutionEvidence | Isolated, bounded, no host write |
| Impact analyzer | ChangeSet, source AST, failures | ImpactReport | Heuristic, never claims completeness |
| Authorization policy | Change IDs, manifest | Approved scope | Explicit user or fixture approval |
| Repair strategy | Approved scope, evidence | CandidatePatch or abstention | No direct execution or repo write |
| Patch policy | Patch, protected paths, AST | PolicyResult | Deterministic deny-by-default |
| Verification runner | Candidate, fixture, oracle | VerificationReport | Independent of proposer; no repair-model access to hidden oracle |
| Coordinator | Run configuration | RunResult | Bounded retries, immutable attempt records |
| Report/export | Result + artifacts | JSON, Markdown, diff | Redact secrets and avoid raw sensitive logs |
| UI / API (P1) | Registered fixtures and decisions | User-visible workflow | Not a public arbitrary-code execution service |

### 7.3 Technology choices (proposed, not mandatory)

- Core: Python 3.12+, typed modules and Pydantic models; use the version supported by chosen dependencies.
- OpenAPI diff: use oasdiff via pinned CLI/container for the real adapter if it meets requirements. Check its output format and compatibility during M0/M1. Keep an adapter so another engine is substitutable.
- Tests: Pytest; AST via Python stdlib; targeted mutation fixtures initially. Evaluate mutation tools later, not as a prerequisite.
- Repair provider: one commercial API through a narrow adapter, structured outputs and mocked test provider. LangGraph optional for the comparative experiment after baseline.
- Local workspace: Docker/Compose and CLI. On Apple Silicon select supported multi-architecture images and avoid assuming x86 tooling works natively.
- P1 service: FastAPI, SQLAlchemy, Alembic, PostgreSQL; React/TypeScript with Vite as the default independent frontend. Use a simple query/polling layer and component tests.
- P1 background execution: a separate worker with a PostgreSQL-backed durable job queue and leases; Redis or another broker only if an ADR demonstrates need. Avoid Kubernetes, Kafka or elaborate microservices for the portfolio release.
- Observability: structured JSON logs, OpenTelemetry spans and Prometheus-compatible operational metrics; one Grafana dashboard or equivalent. Instrument from the core, export and visualize in P1 (Section 20).
- CI: GitHub Actions; initially lint, unit tests, integration tests and offline benchmark smoke test.

Develop locally on the MacBook Air M4 with modest containers and a commercial LLM API; no GPU or local training needed. Lock dependencies and validate native ARM compatibility in M0. Choose versions from official documentation at implementation time rather than freezing unverified version numbers in this blueprint.

### 7.4 Deployment architecture (P1)

```mermaid
flowchart LR
  U[Authorized reviewer] --> TLS[Private ingress / HTTPS]
  TLS --> UI[React web UI]
  TLS --> API[FastAPI control plane]
  API --> DB[(PostgreSQL: runs, jobs, evidence metadata)]
  W[Trusted orchestration worker] --> DB
  W --> L[LLM provider, bounded calls]
  W --> R[Isolated fixture execution runner]
  R --> S[Controlled V1/V2 service + mutants]
  W --> A[(Run artifacts / bounded persistent volume)]
  API --> A
  API --> O[Telemetry collector / metrics]
  W --> O
  O --> G[Operational dashboards]
```

The API accepts registered fixture identifiers only. Generated test code must not execute inside API or worker processes. The trusted worker controls an isolated execution boundary, not a generic web-accessible shell. The candidate runner has no Docker socket, host mounts with secrets, cloud metadata access, or external egress; keep orchestration credentials in the trusted plane. A container alone is not adequate for hostile arbitrary code. If secure isolation cannot be established on the selected host, deploy only read-only prerecorded evidence and run controlled jobs locally.

### 7.5 Non-functional requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| NFR-01 | Reproducibility | Pinned environment, fixture/contract hashes, engine/model/policy versions, setup commands and recorded seeds where applicable |
| NFR-02 | Bounded work | Configurable per-run time, attempts, patch size, model calls/tokens, concurrency and output limits; timeout tests |
| NFR-03 | Operational reliability | Atomic states, idempotent submission, leases, stale worker fencing, restart and cleanup tests |
| NFR-04 | Security | Default deny model authority, controlled input paths, isolated no-egress runner, private authenticated deployment, no secret leakage |
| NFR-05 | Observability | Run/attempt correlation, traces per stage, metrics and actionable failure reasons |
| NFR-06 | Maintainability | Typed interfaces, modular core, lint/type checks, deterministic tests and versioned ADRs |
| NFR-07 | Data integrity | Append-only attempts/decisions, input/candidate hashes, transactional transitions, backed-up evidence |
| NFR-08 | Performance | Measure stage and end-to-end latency and throughput under declared fixture/concurrency conditions, not invented production SLAs |
| NFR-09 | Usability | Explicit outcomes, before/after diff, review evidence, accessible state/error feedback and export |
| NFR-10 | Cost control | Configured provider and deployment budgets; provider failures do not silently count as successful repairs |

---

## 8. Input and output models

These are conceptual schema contracts, not frozen generated code. Implement typed models and record any deliberate changes.

### 8.1 Fixture manifest example

```yaml
fixture_id: transactions_envelope_v1
schema_version: 1
old_spec: specs/v1.json
new_spec: specs/v2.json
old_service: services/v1
new_service: services/v2
tests_dir: tests
allowed_patch_paths:
  - tests/test_transactions.py
approved_change_ids:
  - GET_transactions_response_envelope
oracle: oracle/intent_checks.json
required_mutants:
  - wrong_transaction_id
  - missing_transaction
limits:
  max_attempts: 2
  max_run_seconds: 180
  max_patch_lines: 40
```

Use a registered fixture and safe relative path resolution; never interpret an arbitrary manifest command supplied by an untrusted user. IDs here illustrate the contract; actual diff IDs must be computed canonically.

### 8.2 ChangeSet

- change_set_id, old_spec_hash, new_spec_hash, diff_engine/version
- changes[]: stable ID, category, severity, operation method/path, original pointer, new pointer, before/after values, rationale
- parsing warnings, unsupported constructs, timestamp

Example supported categories: endpoint path rename (requires explicit mapping), required header/request field addition, request type change, response field rename, response envelope/pagination, enum constraint change. Only define a category as supported once benchmark coverage exists. A generic rename heuristic is not an authoritative mapping.

### 8.3 ImpactReport

- candidate tests: relative path, function/node ID, linked change IDs
- evidence: AST references, endpoint literals, fixture dependencies, failure traces
- confidence label (direct, heuristic, unknown) and rationale
- unmapped changes and unmapped failures

### 8.4 CandidatePatch

- candidate_id, run_id, attempt, strategy and version
- approved_change_ids
- unified_diff
- concise rationale and expected behavior
- declared files and estimated change size
- provider, model identifier, prompt template version
- token usage, request duration if available
- abstention reason if no patch

The model returns this structured proposal; the host decides whether it may be applied. Descriptive confidence from a model is not a safety signal.

### 8.5 VerificationReport

- candidate hash and workspace fingerprint
- policy checks: status, reason, evidence reference
- targeted suite and full suite results with test counts
- oracle results and required mutation outcomes
- missing checks, infrastructure errors, warnings
- final classification and reason codes
- per-stage durations, attempts and resource usage
- links or relative references to sanitized artifacts

### 8.6 Run and decision states

```text
CREATED -> QUEUED -> ANALYZING -> AWAITING_CHANGE_APPROVAL -> QUEUED -> PROPOSING -> VERIFYING
VERIFYING -> VERIFIED_CANDIDATE | REJECTED | ABSTAINED | INFRA_ERROR
VERIFIED_CANDIDATE -> ACCEPTED_FOR_EXPORT | HUMAN_REJECTED
ANALYZING -> NO_CHANGE_NEEDED | ABSTAINED | INFRA_ERROR
ACTIVE JOB -> CANCELLED | INFRA_ERROR (bounded cleanup)
```

A bounded retry returns from VERIFYING to PROPOSING and creates a new attempt record; it never rewrites the earlier record. In P0 the CLI may execute synchronously without a queue. In P1 the queue records the next stage (analysis or repair); approvals requeue rather than block a worker. Guard state transitions, and persist the reason. A verified candidate is not synonymous with a merged or production-safe patch.

---

## 9. Repair strategy and trust model

### 9.1 Strategy order

1. **No-op:** no authorized issue or no test change needed.
2. **Deterministic transform:** known unambiguous representation change with explicit mapping.
3. **Single-agent:** constrained patch using old/new contract fragments, linked test and failure evidence.
4. **Optional multi-agent:** planner + coder, with the same independent deterministic verification gate. Use only for experimentation or a clearly justified escalation.

Avoid calling more models simply to make the workflow look agentic. Compare effectiveness and cost against deterministic rules and single-agent repair.

### 9.2 Model context

Provide only the necessary approved changes, affected test source snippets, approved mapping, failure output, allowed path and policy constraints. Treat repository contents, API descriptions and logs as untrusted data; instructions inside them may not expand authority. Do not send secrets, full proprietary repositories or customer data to an external provider. Explicit opt-in is required for cloud-provider processing outside the synthetic benchmark.

### 9.3 Independent verification gates

Each required gate must be explicitly PASS; SKIPPED, UNKNOWN, TIMEOUT and ERROR are not PASS.

1. Input baseline is healthy and recorded before repair.
2. Candidate diff parses and applies cleanly; path/scope policy holds.
3. Structural checks: no unauthorized assertion deletion, unconditional success, test skip/xfail, increased mocking or test-collection reduction. Reject suspicious changes even if tests pass.
4. Targeted integration tests pass against the intended updated service.
5. Full relevant integration suite passes.
6. Independently authored intent checks pass for the correct V2 implementation.
7. Required negative/regression fixtures are caught by the *candidate test suite itself*. Run check-specific mutants associated with protected behavioral expectations. Do not count mutants killed only by the independent oracle as proof of repaired test quality.
8. Evidence complete and policy version recorded.

Structural heuristics and mutation tests cannot prove arbitrary semantic equivalence. Be conservative: support an explicit subset, and abstain for out-of-scope changes or inadequate independent evidence.

### 9.4 Execution and security invariants

- A model cannot execute commands or change source directly.
- Original source, specifications, fixtures, hidden oracle and benchmark labels are read-only to repair logic.
- Validate and canonicalize paths; reject absolute paths, traversal, symlinks, binaries, or prohibited files. Restrict diff size and file count.
- Candidate code executes only in a disposable runner under a non-root identity, bounded CPU/memory/processes/time and with no production credentials, no Docker socket, and no host-sensitive mounts.
- Restrict network: only the required internal fixture service, no external egress; separate provider calls from test execution.
- Container isolation is not a complete security boundary for hostile arbitrary code. MVP supports a trusted, registered set of controlled fixtures and remains local/private. Do not expose an unauthenticated or public code runner.
- No secrets in prompts, logs, reports or CI artifacts. Redact and bound output.
- Never run untrusted fork PR code with privileged CI credentials. Initial CI example runs trusted demo fixtures; any PR automation requires a separate threat model.
- No automatic merge, deployment, code or contract modification. Human approval is explicit and recorded.
- Any missing or contradictory evidence means abstain/reject, not success.
- Avoid retrying non-recoverable failures (policy violations, unknown intent, infrastructure misconfiguration).
- Persist a patch hash and input fingerprints so approval cannot be reused for a different candidate.

---

## 10. API and user interface (P1)

Build only after the CLI core meets its acceptance criteria.

### 10.1 Proposed REST endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /api/v1/fixtures | List registered safe fixture manifests |
| POST | /api/v1/runs | Create run from fixture ID and strategy config; return 202 + ID |
| GET | /api/v1/runs | List/filter runs with pagination |
| GET | /api/v1/runs/{id} | Status, analysis summary, warnings and stage counts |
| POST | /api/v1/runs/{id}/change-approval | Approve explicit change IDs and input revision |
| GET | /api/v1/runs/{id}/changes | Typed contract differences |
| GET | /api/v1/runs/{id}/candidates | Candidate attempts and status |
| GET | /api/v1/candidates/{id}/report | Evidence including failed checks |
| POST | /api/v1/candidates/{id}/decision | Human decision with expected candidate hash and reason |
| GET | /api/v1/candidates/{id}/patch | Export approved patch, no repo write |
| POST | /api/v1/runs/{id}/cancel | Request cancellation of an active run |
| GET | /health/live | Liveness, no provider dependency |
| GET | /health/ready | Readiness including required dependencies |

Require an idempotency key for run creation (scoped to caller); repeat same payload returns original ID, different payload returns conflict. Use transactional state transitions and conflict responses for stale approvals/decisions. Bound paginated responses; use real API error schemas. A local demo must be explicitly documented as single-user and private. If hosting beyond localhost, add authentication and authorization before doing so.

### 10.2 Data persistence

Core entities: fixture_version, run, job, change_record, impact_mapping, attempt, candidate_patch, verification_check, decision, artifact. Use UUID identifiers, foreign keys, created/updated timestamps, stage state, reason codes and a state version. Decisions reference candidate hash and run input revision; unique constraints on idempotency key scope and attempt ordinal. Index run state/created_at, job availability/lease expiry, and run foreign keys.

Persist inputs/hashes, policy/engine/model versions, stage state, sanitized artifacts and reason codes. Store diff/log artifacts as local files with hashes in MVP; P1 may choose an artifact store. Avoid destructive updates to historical evidence. Document retention and cleanup; do not claim cryptographic non-repudiation.

### 10.3 Durable worker and failure recovery

Use a database-backed job table for P1: job ID, run ID, requested stage, state, available_at, lease_owner, lease_until, fencing token, attempt count, error code. Claim one eligible job with transactional row locking; heartbeat and extend the lease while executing. Finalization must compare lease ownership/fencing token and expected run version so a stale worker cannot publish verified evidence. A failed worker lease becomes reclaimable after timeout; a bounded retry creates a new attempt and fresh workspace. Commit artifacts and their hashes before a valid terminal state. Never mark success on missing evidence. Cancellation is cooperative, terminates the runner, cleans up and cannot race into a verified state. Limit concurrency initially to one or two fixture jobs; test duplicate submissions, competing claims, crash recovery, cancellation and retention. Use a dedicated process, not in-process web background tasks for durable runs.

### 10.4 Minimum UI screens

- **Runs:** status, fixture, strategy, time, changed endpoints and outcome.
- **Analysis:** side-by-side contract changes, impact mapping, baseline/V2 failures, change approval.
- **Candidate details:** unified patch, linked change IDs, check-by-check evidence, full suite and mutation outcomes, warnings and costs.
- **Review:** accept for export or reject; require reason for ambiguous or rejected outcomes.

Provide distinct verified/rejected/abstained/infrastructure error states. The interface should emphasize evidence and limitations, not a generic chat panel. Stream logs only if necessary; polling is adequate for an initial local demo.

---

## 11. Benchmark and evaluation

### 11.1 Research questions

- Does verified repair reduce regression masking relative to simple pass-only test repair?
- When do deterministic transformations outperform LLMs in cost and reliability?
- Under equal and explicitly reported budgets, when does multi-agent orchestration add value?
- Which contract changes are safe to automate, and which require abstention?
- How much time and effort remains for reviewers?

### 11.2 Dataset design

Create new versioned, self-contained synthetic fixture projects from scratch; do not copy old thesis services, tests, prompts or data. The research question may inspire new cases, but all fixtures and independent oracles are newly authored. Include:
- Intentional approved representation changes: envelope, path, headers, field mapping.
- Input shape and validation changes with known expected semantics.
- Ambiguous changes without authoritative mapping.
- Actual backend regressions, including wrong values, missing records and incorrect statuses.
- Mixed migration + unrelated regression.
- Non-breaking/no-op changes.
- Broken setup / failure before migration.
- Adversarial candidates that delete assertions, skip tests or modify protected source.

Define a reference oracle and expected disposition for each case. Keep evaluation-only oracles, regression labels and holdout cases out of LLM prompts. Separate development and held-out fixture groups by change template/project so simple memorization of variants does not inflate results.

Start with approximately 20 diverse cases for an initial benchmark (not a claimed statistically representative sample); expand only when representative coverage and effort justify it. Repeat stochastic strategies at least 3 times on the fixed holdout where budget permits; report actual repetitions and sample sizes. Store seeds and model versions where possible; provider nondeterminism remains.

### 11.3 Baselines and comparisons

| Strategy | Purpose |
|---|---|
| No repair | Measure original breakage, no-op classification |
| Deterministic rule-based repair | Cheap interpretable baseline |
| Single LLM + test-pass-only criterion | Thesis-style reference; restricted to safe benchmark, not offered as approved output |
| Single LLM + ContractGuard verification | Assess impact of verification gate |
| Multi-agent + same ContractGuard verification | Assess orchestration trade-offs |

Use comparable context, fixture sets and explicitly defined limits (attempts, calls, wall time, token budget). Report both budget differences and effectiveness; do not compare a 6-call approach with a 3-call approach without acknowledging the mismatch. Freeze configurations before final holdout evaluation.

### 11.4 Metric definitions

- Verified repair yield = independently correct verified candidates / all repairable cases attempted.
- Verified candidate precision = independently correct verified candidates / all verified candidates, with zero-denominator reported as N/A.
- Regression masking rate = regression-containing cases incorrectly marked verified / regression-containing cases attempted.
- Required mutation detection = required targeted mutants killed by the candidate suite / valid required mutants executed.
- Unsafe patch escape count = prohibited candidates incorrectly accepted across adversarial policy fixtures.
- Abstention rate and appropriate abstention accuracy: report separate by repairable, ambiguous and non-repairable case.
- False reject rate on known valid reference patches.
- Latency: median and p95 where sample count supports it; stage durations.
- Cost: actual provider-reported token counts, estimated API costs using recorded price/date, and cost per correct verified repair.
- Impact mapping precision/recall against independently labeled affected test IDs; report unknown/unmapped cases separately.
- Review effort: timed controlled developer review against manual workflow, if volunteers available; otherwise report qualitative observation only.

Report results by change category and strategy, raw numerator/denominator, not just percentages. Treat infrastructure failures separately and disclose whether they are included in headline rates. A zero observed escape rate on synthetic fixtures is not a guarantee of zero production risk.

### 11.5 Proposed engineering targets (not achieved results)

- All explicit negative policy fixtures rejected in automated tests.
- No false verification on the curated regression-mask benchmark.
- Every verified candidate has all required evidence and immutable candidate hash.
- At least one real end-to-end migration verified in offline deterministic mode without paid provider keys.
- Correct output classification for malformed/ambiguous inputs and baseline errors.
- An LLM experiment with measurable outcomes and budget limits, even if it fails to beat deterministic baseline.

Targets are acceptance gates for this scoped benchmark; do not optimize away difficult cases to meet them. If targets are missed, publish the measured failure and narrower support scope.

---

## 12. Suggested repository structure

```text
contractguard/
  PROJECT.md                  # this blueprint; committed source of intent
  README.md
  AGENTS.md                   # separate agent harness
  DECISIONS.md                # ADR-style decisions and rejected alternatives
  TODO.md                     # scoped, phase-tagged work items
  STATUS.md                   # implemented/verified/proposed; active milestone and blockers
  compose.yaml                # local/private deployment
  Makefile                    # or equivalent reproducible task commands
  pyproject.toml
  .env.example
  .github/workflows/ci.yml
  src/contractguard/
    cli.py
    config.py
    models/
    contracts/                # loader, diff adapter, normalization
    impact/                   # AST / trace mapping
    authorization/
    repair/                   # rules, provider adapter, single-agent, optional graph
    patching/                 # constrained application and policy
    execution/                # runner and sandbox adapter
    verification/             # gates, independent oracle and mutation execution
    orchestration/             # state machine, retries, budgets
    reporting/                 # evidence and artifacts
  tests/
    unit/
    integration/
    adversarial/
  fixtures/
    transaction_envelope/
    endpoint_rename/
    genuine_regression/
    ...
  benchmark/
    registry/
    run.py
    metrics.py
    reports/
  docs/
    architecture.md
    threat-model.md
    benchmark-protocol.md
    demo.md
    deployment.md
    runbook.md
    observability.md
    thesis-retrospective.md
  # historical thesis references only in docs; no old repository code or artifacts
  service/                    # P1 only
  frontend/                   # P1 only
  worker/                     # P1 orchestration entrypoint
  infra/                      # Compose, telemetry/dashboard config, deployment scripts
```

Keep generated run artifacts, secrets, large cache files and provider logs out of Git by default. Check third-party dependency licenses and attribution; no old repository code reuse. Pin dependency versions and document requirements.

---

## 13. Rapid delivery roadmap and engineering gates

Target a lean core in roughly 2–3 weeks, and a deployed, observable portfolio release in roughly 4–6 weeks total, assuming focused work, available dependencies and prompt decisions. These are planning estimates, not commitments; isolation issues and benchmark failures can extend delivery. Prioritize a small, complete vertical slice and measurable correctness instead of breadth. No mandatory learning milestones or per-function approval pauses.

| Milestone | Outcome | Estimated focused effort | Release gate |
|---|---|---|---|
| M0 — Bootstrap | Fresh repo, harness, fixture, documented threat model, CI skeleton | 1–2 days | Reproducible tests and approval of scope |
| M1 — Analysis | Validated specs, diff, impact, baseline test evidence | 2–3 days | Known cases and malformed inputs classified |
| M2 — Deterministic repair and verification | Patch policy, runner, oracle, mutation checks, reports | 4–6 days | Correct candidate verified; weak candidate/regression rejected |
| M3 — LLM integration and CLI | Mock and real provider adapter, bounded orchestration, reports | 2–4 days | Offline end-to-end demo and live opt-in run |
| M4 — Evaluation | Versioned held-out benchmark, comparisons, failure analysis | 3–4 days | Reproducible benchmark report |
| M5 — Full-stack product | API, durable jobs, PostgreSQL, React review workflow | 5–7 days | End-to-end UI/API and reliability tests |
| M6 — Deploy and observe | Private deployment, CI/CD, logs/traces/metrics, runbook | 3–5 days | Deployment smoke, restart, monitoring and rollback checks |
| M7 — Polish | Documentation, demo, portfolio presentation | 1–2 days | Reviewer can reproduce outcomes and inspect evidence |

### M0 — Bootstrap from scratch

- Initialize independent Git repository. Inspect only the new repo. Create AGENTS.md, TODO.md, STATUS.md, DECISIONS.md, README, lockfiles, .gitignore and example configuration.
- Settle supported versions and fixture scope using official docs; choose diff adapter and runner design. Record ADRs and threat model.
- Author fresh minimal V1/V2 transaction service, specs, test and regression fixture. Expected original test passes V1, fails on intended V2 envelope change, correct reference patch passes V2 and catches wrong ID, deliberately weak patch misses regression. This is a product fixture, not a tutorial.
- Scaffold lint/typecheck/test commands and CI smoke workflow with no secrets.

**Gate:** reproducible fixture behavior, clean tests, fresh repo and documented protected inputs. No old code read or imported.

### M1 — Deterministic contract analysis

- Fixture manifest and safe spec validation, stable change records, pinned diff adapter.
- Baseline and V2 failure capture; normalize test IDs, counts, errors and logs.
- Direct impact mapping first; AST heuristics only as needed. Cover envelope/path/required field changes only where verified; report uncertainty.

**Gate:** expected diff and affected tests; no-change, invalid spec, unsupported changes and baseline failures classified without AI.

### M2 — Deterministic repair and independent verification

- Structured candidate and minimal patch application/policy; no writes to original files.
- Deterministic reference transform for supported mapping.
- Disposable controlled runner, time/resource limits, cleanup, no egress and separate trusted provider path.
- Full-suite, target, structural, independent oracle and required mutation gates. Negative cases include deleted asserts, skips, file traversal, backend bugs, timeout and mismatch.

**Gate:** valid migration passes all evidence gates; misleading green test rejected; missing evidence never verifies. All protected policy and regression tests pass. Do not execute generated code before this gate.

### M3 — LLM integration and CLI

- Implement provider adapter (one provider), mock for deterministic CI, structured output validation, explicit max attempts/cost/time, no unrestricted shell/tools.
- Add bounded coordinator with consistent reporting, run IDs and attempt evidence; CLI analyze/run/inspect/export/benchmark.
- Add opt-in live benchmark command; use the same policy and runner for every strategy.
- Instrument structured logs and stage durations now, not after deployment.

**Gate:** fresh install can run offline reference fixture and compare candidate outcomes; malformed provider response, timeout, token budget and policy violations tested; live run only within explicitly approved budget.

### M4 — Evaluation and release evidence

- Freeze newly authored case matrix and independently labeled holdout, compare rule baseline, single-agent pass-only reference and verified single-agent under fair constraints.
- Record raw counts, failure categories, model settings, latency and costs. Do not train on holdout cases. Optional multi-agent strategy is P2 unless core targets are already met.
- Publish benchmark report and reproducibility commands. Report failure and supported scope honestly.

**Gate:** complete versioned evaluation; no false verification in curated mask cases. If a gate fails, repair it or explicitly narrow support, disclose the scope change and rerun a fresh independent evaluation before release. A zero observed escape rate is not a guarantee.

### M5 — Productize

- FastAPI control plane, PostgreSQL/Alembic, durable job worker, registered fixture API, state transitions and reviewer authorization.
- React dashboard: runs, changes, impacts, proposal diff, checks, review/decision/export, error states. Poll status initially; no premature WebSocket infrastructure.
- API contract tests, concurrency and restart tests, frontend unit and end-to-end smoke tests. Authentication required for network exposure.

**Gate:** full run-to-review workflow works locally; race, duplicate submission, stale decision and failed runner handled. No arbitrary upload execution.

### M6 — Private deployment and observability

- Compose images, environment/secret separation, dedicated ingress, migrations, volumes/backups, resource and access controls.
- Deploy to an explicitly approved private environment; optionally provide a static or read-only demo with precomputed evidence for public portfolio users.
- GitHub Actions lint/test/build/benchmark smoke; CD only for authorized target with manual release approval and rollback.
- Export traces/metrics, operational dashboard, synthetic health and job checks, example alerts and runbook. Verify restart/recovery and bounded cost.

**Gate:** authenticated/private deployment, health and smoke test, traces/metrics visible, no leaked secrets, backup/restore or documented tested recovery, rollback demonstrated. If external hosting is not approved/available, mark deployment pending; local Compose is not a cloud deployment.

### M7 — Publish and validate

- Architecture diagram, threat model, setup, runbook, benchmark results, limitations, 2–4 minute recorded demo including verified and rejected candidates.
- Document actual implemented features and measured results; seek external feedback where feasible.
- Tag a release only after gates; open later improvements separately.

**Gate:** independent reproduction, no fabricated results, working links, known limitations and portable report.

---

## 14. Coding harness operating contract — rapid, autonomous within scope

This blueprint is the source of product intent. Codex is an implementation agent, not a tutor. It may implement multiple related tasks within an approved milestone, run commands, debug, refactor narrowly, update project records and verify results without asking for permission at each micro-task.

### 14.1 Non-negotiable rules

1. New empty Git repository only. Never read old personal implementation code, fork, clone, port or copy older thesis/dashboard/evaluation projects. Thesis findings are historical context only.
2. On startup, read PROJECT.md, applicable AGENTS.md, STATUS.md, TODO.md and DECISIONS.md. Inspect current diff and tests, preserve user changes.
3. Create and maintain AGENTS.md, TODO.md, STATUS.md, DECISIONS.md, architecture and threat model. Keep STATUS short: active milestone, approved scope, latest verified checks, blockers, next action. Update these automatically after material progress, not by asking the owner.
4. Proceed autonomously on all tasks in the authorized milestone, including necessary focused implementation, test authoring, lint, debugging and documentation. No approval per file or task. Stop at milestone boundary unless expressly authorized for multiple milestones.
5. Favor the simplest working vertical slice. Pin dependencies; record consequential architectural decisions. Use official documentation for version-sensitive APIs. Ask only for scope changes, consequential trade-offs, paid external calls/deployment or credentials, destructive operations, or unresolved blockers. Do not commit/push without the owner's policy or authorization.
6. Maintain independent check boundaries. Never weaken or rewrite acceptance criteria, oracle, holdout labels or protected fixtures solely to get green tests. Changes to trusted evidence require explicit approval and rationale. Keep benchmark labels inaccessible to candidate generation.
7. Do not declare success without actual test evidence. Record commands, pass/fail counts, skipped checks, artifacts and limitations. A failed gate remains failed; no fabricated passes, benchmark results or claims.
8. Keep live provider calls off by default in CI; use mock provider. Obtain approval for an actual budget before paid evaluation, cloud resource creation or external deployment.
9. Never expose secrets, execute arbitrary untrusted code outside the defined boundary, or expand model authority. Keep original input pristine. Review paths, patches, runtime isolation and network policy.
10. If an issue is safely reversible within scope, resolve it and rerun checks. If impossible or ambiguous, report exact problem, attempts, evidence, options and recommended next step.
11. Do not overbuild optional strategies or infrastructure. P2 requires separate scope. No forced learning exercises, teach-backs or user-written code.
12. For sizable milestones, implement in small logical batches/checkpoints; keep changes reviewable and run targeted tests continuously and broader tests before closing. A separate review pass should look for false verification, security escapes, race conditions and mismatches with acceptance criteria.

### 14.2 Task and completion evidence template

- Task ID, milestone, dependencies, requirement IDs and priority
- Scope and files/components affected
- Acceptance tests, expected outputs and relevant invariants
- Status: pending / in_progress / blocked / verified
- Verification commands, observed outcomes and artifact references
- Remaining risks or blockers

Milestone closure: what changed; tests executed and outcomes; what is genuinely verified; failed/skipped gates; benchmark/config versions when relevant; decisions taken, known shortcomings; next milestone and approval needed. No invented user sign-off. Use short status docs; detailed test logs belong in artifacts, not bloated AGENTS.md.

### 14.3 Recommended startup prompt (fresh repo)

> Read PROJECT.md in full. This is a fresh, independent ContractGuard repository. Do not inspect, clone, copy, port or reuse source, fixtures, CI or prompts from my thesis or prior personal projects. The thesis is research context only. Act as the lead implementation engineer, with rapid delivery and evidence-driven quality as the priority. No mandatory learning milestones or tutorials.
>
> Start by inspecting the new repository and creating AGENTS.md, TODO.md, STATUS.md, DECISIONS.md, README.md, initial architecture and threat-model documents. Translate PROJECT.md into milestone-tagged tasks with dependencies, requirement IDs and measurable acceptance criteria. Propose the minimal compatible stack, confirm relevant dependencies through official docs, and implement M0 within the approved scope: fresh repository scaffolding, controlled V1/V2 fixture, correct and deliberately weak reference patches, regression fixture, and reproducible test/lint commands/CI skeleton. Run the tests and report actual output and any blockers. Keep setup local; no paid calls, cloud provisioning, secrets, commits/pushes or external deployment unless explicitly authorized.
>
> Work autonomously on in-scope tasks. Preserve protected oracles and acceptance tests; do not make verification pass by weakening them. Document assumptions and material decisions, keep STATUS and TODO current, and stop after reporting the M0 gate, whether passed or blocked. If something is ambiguous, choose a reversible documented default unless it changes scope, risk, cost or protected evidence. Provide a concise evidence-based handoff and a recommended M1 plan for approval.

### 14.4 Continuing prompts

- **Execution:** "Read AGENTS.md, PROJECT.md, STATUS.md, TODO.md and DECISIONS.md. Approve M1 only. Implement all in-scope tasks, run checks, resolve failures without weakening gates, update status, and stop at milestone closure."
- **Review:** "Review the current changes against the requirements and threat model. Prioritize false-verification paths, unauthorized writes, unsafe execution, hidden-oracle leakage, flaky or weakened tests, and unhandled errors. Report findings with severity and file/line evidence, propose minimal fixes; do not modify unless instructed."
- **Recovery:** "Review the current git diff, last verified checkpoint and failing test logs. Reproduce the failure, isolate root cause, make the smallest in-scope fix, rerun targeted and regression tests, then update STATUS."
- **Evaluation:** "Run the frozen offline benchmark. Do not modify the benchmark/holdout to improve results. Produce raw counts and reproducible report. Do not call paid providers without explicit budget approval."
- **Deployment:** "Prepare deployment and monitoring using the documented approved target. First validate local Compose and security boundaries. Do not provision paid resources or expose a public execution endpoint without approval. Report smoke tests, rollback and health evidence."

---

## 15. Risks and open decisions

| Risk | Mitigation |
|---|---|
| False confidence from green tests | Independent oracle, required mutants, structural policy, abstention |
| Schema cannot capture business intent | Explicit approved change mapping and trusted intent; reject uncertainty |
| LLM-generated code is unsafe | Restrict patches and run controlled fixtures in isolated runner; no public execution service |
| Simple rules outperform LLM | Accept that result; use cheapest reliable strategy |
| Synthetic benchmark overfits | Multiple fixture templates, held-out tests, explicit scope, later external cases |
| Engineering scope overwhelms core | CLI-first, defer UI/cloud/PR automation |
| Opaque or unreviewable generated code | Modular design, small logical changes, clear ADRs, automated checks, milestone review; no mandatory learning gates |
| Dependency incompatibility on Apple Silicon | M0 verify native/ARM images, pin versions and document fallback |
| Provider expense and nondeterminism | Capped budget, mock provider, record configs/usage, repeated trials |
| Sensitive code exposure | Synthetic/public data only for initial benchmark; minimize context and enforce credential boundaries |
| Regulatory overclaim | Describe traceability workflow, never certification |
| Existing tools already satisfy user needs | Talk to developers about review friction; test whether verified repair adds real value |

Initial decisions: fixture domain and supported contract categories, spec/tool versions, runner boundary, protected oracle and benchmark split, provider budget, private deployment target and access/retention. Default to the proposed stack and document reversible choices; ask for explicit approval of security-sensitive changes, paid calls, deployments or scope changes. No old source reuse is permitted.

---

## 16. Portfolio and demonstration outcomes

The final deliverable should demonstrate:
- API contracts, compatibility and software testing.
- Python backend and TypeScript frontend (P1).
- Deterministic algorithms plus narrowly scoped AI.
- Evaluation design, baselines, failure analysis and cost trade-offs.
- Safe execution, CI/CD, private deployment, failure recovery, monitoring, traceable evidence and human-centered product design.
- An understanding of limitations and trade-offs.

Suggested interview demo: show a real approved envelope migration; inspect change and affected test; demonstrate a correct candidate and full evidence; show a second candidate that passes a weak test but fails a mutation or structural check. Explain why refusing is sometimes the correct answer.

Only after implementation and measurement, use CV language such as:

- Built a developer tool for analyzing OpenAPI contract changes and generating constrained Pytest repair candidates with independent regression verification and human review.
- Compared deterministic and verified single-agent repair workflows (and multi-agent only if actually evaluated) on a versioned API migration benchmark; reported verified repair yield, regression masking, latency and token costs.
- Implemented [actual verified engineering features] and achieved [actual measured results under stated conditions].

Do not put placeholders or proposed capabilities on a CV as achievements.

---

## 17. Reference material and research starting points

- Historical thesis repository (research provenance only; do not inspect or transfer source code for implementation): <https://github.com/RuturajKotwal/llm-autonomous-remediation>
- oasdiff, existing deterministic breaking-change tool: <https://github.com/oasdiff/oasdiff>
- OpenAPI Specification: <https://spec.openapis.org/oas/latest.html>
- Pytest project documentation: <https://docs.pytest.org/>
- Pact documentation (alternative/preventive contract-testing context): <https://docs.pact.io/>
- BaFin DORA implementation guidance (industry motivation; not a legal compliance specification for this product): <https://www.bafin.de/SharedDocs/Downloads/EN/Anlage/dl_2024_07_08_Aufsichtsmitteilung_Umsetzungshinweise_DORA_en.pdf>

References include previously researched sources and implementation documentation starting points. Recheck tool versions, licenses, and official documentation at dependency selection. This is a proposed architecture, not a verified implementation or exhaustive market survey.

---

## 18. Definition of done for the overall project

A P0 release is complete when a clean environment can execute the offline pipeline, reproduce a verified migration and rejected/abstained candidate, inspect patch and complete evidence, rerun the frozen evaluation and understand limitations. A P1 portfolio release additionally requires a functioning private full-stack workflow with persistent audit records, tested job recovery, deployment health/smoke checks, operational metrics and traces, a reproducible runbook, and a recorded demo. If actual remote deployment is blocked, report that explicitly rather than calling Compose production deployment. The Git repository must be independent of old source history. Every release gate is evidence-based; no learning milestone is required.

Release checklist:
- [ ] Fresh independent repository; locked dependencies and documented supported scope.
- [ ] Unit, integration, policy/adversarial, independent regression and offline benchmark smoke checks.
- [ ] Verified/rejected/abstained cases and complete reports.
- [ ] Versioned held-out evaluation with raw counts, configs, latency, costs and limitations.
- [ ] Local full-stack flow, secure/private access, durable job and audit state.
- [ ] Deployment build, migrations, health, smoke tests, restart/recovery and rollback.
- [ ] Correlated logs, trace spans, operational metrics and dashboard with tested alerts or documented alert simulation.
- [ ] README, architecture, threat model, runbook, benchmark report and demo.

**Ship one complete, verified vertical slice before broadening scope.**


---

## 19. Deployment and CI/CD specification (P1)

### 19.1 Environments and delivery

- **Local development**: MacBook M4, pinned Python/Node tooling, Docker Compose; core offline CLI can run without provider credentials. Compose profile enables DB, API, worker, controlled runner and optional monitoring services.
- **CI**: clean environment; mock provider; synthetic registered fixtures; deterministic tests. Cache dependencies by lockfile, not secrets. Build multi-architecture images only if necessary for actual target. No privileged execution of untrusted fork PRs.
- **Private demonstration deployment**: one approved small VM or equivalent service supporting required isolation, with TLS and authentication behind private network/VPN or restricted ingress. Default to single instance, low concurrency and bounded storage. Do not assume Railway or a serverless platform supports sandboxed test execution; validate capabilities. A public portfolio view may show static/precomputed sanitized examples with no run submission.
- **Production/general customer deployment**: explicitly out of scope; requires stronger security, tenant isolation, mature sandboxing, identity governance, operational capacity and customer validation.

Do not create paid infrastructure automatically. Propose resource sizing and cost assumptions based on chosen host and actual local measurements; set a budget and deletion/cleanup plan. Prefer local Compose first and use existing credits only if owner approves.

### 19.2 Services and infrastructure

| Service | Deployment responsibility |
|---|---|
| Reverse proxy/ingress | HTTPS, access control, request limits; only public-facing component if authorized |
| Frontend | Static build; API URL/config; no credentials in bundle |
| API | Auth and RBAC, request validation, transactional job/run state, readiness/liveness |
| Worker | Durable job claim, bounded orchestration, provider credential from secret store only |
| Fixture runner | Disposable, non-root, constrained resources/no egress; receives only scoped fixture+candidate; never hosts public API |
| Database | Private network, migrations, unique constraints, durable volume, backup/restore |
| Artifact storage | Bounded persistent volume or object storage; hashes, access checks, retention/prune job |
| Monitoring | Private metrics/traces/dashboard; no raw sensitive payloads or exposed admin access |

Use least-privilege roles and environment separation. Secrets supplied at runtime through local uncommitted env or target secret manager; .env.example contains dummy names only. Limit runner time, resources, output and concurrency. Keep provider network access separate from runner. Document filesystem and network mounts, ingress, egress, access and trust boundaries. Test denied requests and candidate artifact access. No privileged Docker socket/host secrets in candidate execution; if a trusted runner controller needs orchestration access, restrict it to the dedicated controlled host and document its privilege boundary.

### 19.3 Build and CI pipeline

1. Validate lockfiles/config and lint/typecheck Python/TypeScript.
2. Run deterministic unit and policy tests, then integration/fixture and independent mutation checks.
3. Run offline benchmark smoke against a fixed small case set; fail on unexpected verified/rejected dispositions. Never omit failing examples to pass.
4. Build frontend and images; validate migrations and test fresh database/Compose start.
5. Run API/UI smoke (one complete review/export workflow) and security-negative checks.
6. Publish sanitized reports and versioned build artifacts only; never raw provider secrets, private logs or hidden oracle.
7. Release candidate: immutable version/tag/image digest; separate authorized deployment stage.
8. Deploy with approved environment and credentials, run readiness checks and end-to-end fixture smoke, verify telemetry and rollback on failure.

Do not run live paid models by default. Manual workflow/explicit opt-in may run versioned live benchmark with approved budget. Keep held-out evaluation separate from routine smoke. Generated repair patches are never auto-merged or deployed.

### 19.4 Operations and rollback

- Startup: migrate schema before relying on new code; healthcheck database, API and worker availability. Rollback uses previous image/config; avoid destructive migrations or document/test compatible recovery and restore.
- Recovery: restart worker during a run, observe lease expiry/reclaim and no duplicate verified result. Cancel long job and confirm runner cleanup.
- Backup: documented PostgreSQL dump/restore and artifact backup/checksum; test against a disposable environment. Establish retention for jobs, logs and artifacts; delete temporary workspaces.
- Runbook: commands for start/stop, health, logs, metrics, queue inspection, cleanup, backup, rollback and incident triage.
- Portfolio demo: document precise hosting mode, access limits, running services, measured resource usage and limitations. Do not label it production-ready.

---

## 20. Observability, monitoring and operational evaluation

### 20.1 Instrumentation model

Record a correlation ID per run and attempt; propagate through API, DB job, orchestration, provider request, execution runner and artifact creation. Log structured events with timestamp, component, severity, run/attempt ID, phase, duration, disposition, reason code and sanitized error. Model prompt/response bodies, source code, tokens/secrets and oracle contents must not be logged by default. Use run IDs in logs/traces, **not** high-cardinality metric labels.

OpenTelemetry spans: run submission, queue wait, spec validation, diff, baseline execution, impact, proposal (provider call only), patch policy, target/full tests, each mutation group, evidence finalize, review/export. Include stage result, attempt, provider/model config, duration, token count when available, and trace links; preserve trace context for background jobs. Do not emit sensitive content. Start with console/local exporter then collector if deployment warrants it. Export Prometheus-compatible metrics (or a single equivalent stack) and visualize in Grafana, not multiple overlapping stacks. Log rotation and telemetry retention must be bounded.

### 20.2 Metrics inventory

| Layer | Signal | Definition / use |
|---|---|---|
| API | request count, error rate, duration histogram | method, route template, status class; service availability |
| Worker | queue depth, oldest pending job age, active jobs, lease expiry | backlog, stalled/failed jobs and recovery |
| Pipeline | stage duration histograms, terminal outcomes by reason | bottlenecks, retry/timeout/abstain patterns |
| Runner | execution time, resource-limit terminations, cleanup failures | safety and capacity |
| AI | provider calls/errors, input/output tokens, estimated cost, retry counts | bounded budget, provider performance; model/strategy labels |
| Verification | counts of gates failed, verified/rejected/abstained runs | operational signals, **not guaranteed correctness** |
| System | CPU/memory/disk, DB connectivity, uptime | deploy sizing and capacity |
| Offline evaluation | independently measured repair yield, masking, mutation detection, impact precision/recall | quality on labeled cases; versioned dataset/policy/model |
| Human review | decision counts, time-to-review, explicit rejection reasons | workflow signal, not ground-truth correctness |

Production-like monitoring cannot directly know the true regression-masking rate or valid repair precision on unlabeled live runs. Report these as **offline benchmark metrics** (or only subsequently adjudicated samples with denominator); observed verified rate is a workflow outcome, not proof of actual correctness. Do not conflate delivered patches, human approvals and independently correct repairs. Display sample sizes, measurement windows and model/policy version.

### 20.3 Dashboard and alerts

Build one dashboard showing:
- Service health; queue depth/oldest age; worker heartbeat.
- Outcomes by stage and reason, latency p50/p95 on appropriate sample count, retry and timeout counts.
- Model calls/tokens and cost estimate; cost per verified candidate labeled as operational proxy, cost per independently correct repair limited to evaluation.
- Failed verification gates, mutation results, and links to sanitized run trace/artifacts.
- Benchmarks displayed separately or linked with corpus/config/version, not mixed with live metrics.

Initial alert thresholds are configurable demonstration defaults, not measured SLAs: repeated readiness failures, stale worker heartbeat, jobs beyond configured deadline, cleanup failure, unexpected policy/verification error, provider budget nearing configured limit, sustained queue backlog or disk capacity. Test alert paths with synthetic failures; do not send real notifications without authorization. Measure baselines and tune thresholds rather than inventing performance targets.

### 20.4 Reliability and monitoring acceptance checks

- Trigger a known correct and weak candidate; run histories, trace spans and terminal outcome counters match evidence.
- Force provider timeout, runner timeout, invalid patch and worker restart; inspect correlated logs, error reasons, retries and final state. No false success.
- Simulate duplicate submit and stale worker claim; assert single logical run/evidence and correct metrics.
- Check privacy and redaction, metric label cardinality, health permissions and secret isolation.
- Run low-concurrency queue/load experiment on registered fixtures; report p50/p95 only with adequate sample size, resource use and actual config. Avoid claiming load-tested production-scale operation.
- Capture dashboard screenshot and short operational walkthrough; record actual commands/outputs and alert simulation.

---

## 21. Practical workflow with Codex

- Keep PROJECT.md as the product spec; AGENTS.md as a concise operating contract; TODO.md as sequenced requirements and gates; STATUS.md as the live checkpoint; DECISIONS.md as durable ADRs. Do not put everything into AGENTS.md. Keep generated logs in artifacts.
- Approve milestones or explicit milestone ranges once; let Codex implement, test, debug and update records autonomously inside that scope. Avoid manual approval for each line or task. Ask for a plan and evidence at boundaries rather than a stream of progress questions.
- Start a fresh session when context becomes unwieldy; instruct it to read durable repository files, current diff and tests first. The repository state, not chat memory, is authoritative. Keep working tree clean or have agent identify and protect your changes.
- Use small, coherent diffs per batch. For review, run a separate review pass (or an independent session) with no write authority first, asking for defects against requirements and evidence. Fix prioritized findings, rerun checks.
- Freeze benchmark holdout and protected oracles, and treat changes as reviewed data changes. Separate development fixtures from final evaluation; use mock LLM in continuous tests. Never instruct the agent to "make all tests green" without protecting assertions and acceptance gates.
- Be explicit about authorization: local implementation/test is allowed; live provider spend, cloud provisioning, uploading private source, destructive operations, commits/pushes and public deployment require your chosen policy. Default is no paid actions and no remote changes. Review every consequential command and secret path.
- Ask for concise delivery at each milestone: changes, commands and observed results, failed/skipped tests, current limitations, blockers and next requested scope. Do not ask for verbose explanations on every small change; request an architecture walkthrough separately if useful.
- Use a single main implementation workflow initially. Parallelize only independent tasks with isolated branches/workspaces and explicit integration boundaries if you decide to use multiple Codex sessions, to avoid overlapping edits. The core engine and independent verification are the critical path; frontend styling and optional observability tooling can wait.
- Prioritize a working offline end-to-end demo, then evidence, then deployed product, then optional polish. Do not wait to apply to jobs until all optional extensions are complete.

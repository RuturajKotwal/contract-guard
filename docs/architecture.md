# Architecture

## M1 deterministic analysis

```mermaid
flowchart LR
  Registry["Registered fixture and byte pins"] --> Specs["Bounded OpenAPI normalization"]
  Specs --> Diff["Pinned oasdiff adapter"]
  Diff --> Changes["Typed change set"]
  Registry --> Baseline["Trusted V1 Pytest workspace"]
  Baseline -->|Healthy| Updated["Trusted V2 Pytest workspace"]
  Changes --> Impact["Static impact and observed failures"]
  Updated --> Impact
  Impact --> JSON["Versioned JSON analysis report"]
```

The fixture registry maps an ID to checked-in fixture paths. A schema-versioned manifest declares the input file hashes, execution files, protected oracle and expected Pytest node IDs. The engine reads and verifies the files once, then uses that byte snapshot for spec loading, test staging and AST analysis. V1 and V2 each get a fresh workspace and process. The trusted Pytest plugin records exact node IDs and setup, call and teardown phases. The engine reconciles this evidence with expected test inventory and process exits before using the results.

The contracts package keeps OpenAPI input normalization, the oasdiff process adapter and change normalization separate. The adapter runs local validation and breaking-change checks with explicit configuration and timeout and output limits. Code derives supported change IDs from canonical typed fields. Change sets also include normalized spec digests and the pinned engine version. The report lists each input's raw digest for provenance.

Impact analysis correlates literal `client.<method>(path)` calls with changed operations and run outcomes. A direct static association identifies likely impact. Route-template matches are heuristic. Dynamic URLs, helper indirection and ambiguous associations are reported as uncertain or unmapped when the available evidence cannot link them. The controller requests human change review only when every breaking finding and observed failure has sufficient direct evidence.

M0's reference-patch and mutant smoke stays separate from M1 analysis. It tests the two hand-authored patches, protected fixture semantics and mutation behavior. The M1 subprocess receives only pinned executable fixture files. The manifest fingerprints the oracle for verification.

## M2 deterministic verification

```mermaid
flowchart LR
  Fresh["Fresh analysis and pinned inputs"] --> Scope["Explicit hash-bound approval"]
  Scope --> Rule["One-line envelope rewrite"]
  Rule --> Policy["Exact patch and structural policy"]
  Policy --> Suite["Disposable Pytest containers"]
  Control["Trusted controller"] --> Service["Separate fixture containers"]
  Suite -->|Unix socket| Service
  Service --> Probe["Independent service observations"]
  Oracle["Pinned intent and check-specific mutant expectations"] --> Compare["Independent comparison"]
  Probe --> Compare
  Suite --> Result["Versioned gate report"]
  Compare --> Result
```

Approval is a local explicit decision for a canonical change and input revision. Verification repeats M1 analysis and admits the single registered response-envelope change. The strategy reads one consumer source snapshot and builds a unified diff. The policy parses one exact-context hunk, validates its path and size, and checks that its single line replacement equals the authorized rewrite. Only resulting bytes go to a disposable candidate payload. A failed structural check stops a submitted patch. The digest-pinned M0 weak reference may run for diagnosis and retains its failure.

The controller stages service and suite payloads separately. The M2 test client fixture drives the same consumer assertions over HTTP on a Unix socket. Healthy V2 runs target and full suite in separate containers. The controller reads the existing independent oracle and compares a trusted service probe against it and the saved V2 contract. For each required mutant, the probe confirms the exact seeded regression before the candidate test runs. A kill requires the expected failure in the candidate's call phase. The oracle's observation alone supplies no kill credit.

The result includes the fresh analysis ID, bound approval, candidate diff and hash, workspace fingerprint, pinned runner image ID and resource limits, baseline and suite evidence, per-mutant disposition and cleanup. All required gates must pass for a verified candidate.

## Later milestones

M3 adds the provider adapter, bounded coordinator and full CLI. M5 wraps the same core with a control plane, durable jobs and review UI. Provider credentials, deployment services and protected evaluation material stay outside candidate execution and provider context.

## M3 provider proposals and review

```mermaid
flowchart LR
  M2["Fresh analysis and hash-bound approval"] --> Context["Minimal approved context"]
  Context --> Gateway["Versioned proposal gateway"]
  Gateway --> Mode["Mock, replay, or DeepSeek"]
  Gateway --> Ledger["Transactional live reservation and reconciliation"]
  Mode --> Schema["Versioned single-line edit"]
  Schema --> Patch["Exact match and controller-built diff"]
  Patch --> Gate["M2 patch policy and independent Docker verification"]
  Gate --> Store["Run report and JSON events"]
  Store --> Review["Hash-bound review and export"]
```

The gateway is called only after the M2 change-authorization gate. It receives the scoped original consumer source and a normalized expected failure. The proposal supplies the approved change ID and two exact lines. The controller resolves the path from trusted scope, checks the original line has one match inside the authorized test, and builds the diff with the existing builder. The same M2 structural, isolation, healthy-suite, oracle, mutation and cleanup gates decide the outcome across strategies. The M3 report wraps the existing verification schema and adds provider and attempt evidence. The deterministic CLI entry point generates its patch independently.

The local CLI creates unique run directories with exclusive final reports. An explicit review binds the verified candidate to the stored report and patch hashes. Export rechecks policy, input pins and the accepted review. It emits the patch for the operator. [Configuration and telemetry](llm-configuration.md)

The analysis report times oasdiff and trusted baseline and updated suite execution. M3 records per-request provider latency, total verification time and isolated suite and mutation durations. Authorization, patch policy, isolation setup, independent intent and cleanup currently record outcomes without separate stage timers.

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

M0's reference-patch and mutant smoke stays separate from M1 analysis. It tests the two hand-authored patches, protected fixture semantics and mutation behavior. The M1 subprocess receives only pinned executable fixture files. The manifest's oracle is fingerprinted for later stages.

## Later milestones

M2 introduces change authorization, constrained patch policy, candidate execution in an isolated Linux runner, and independent verification. Candidate and fixture service will run in separate execution contexts. The candidate sees only the required per-run fixture connection, and the trusted controller captures evidence and requires all verification gates.

M3 adds the provider adapter, bounded coordinator and full CLI. M5 wraps the same core with a control plane, durable jobs and review UI. Provider credentials, deployment services and protected evaluation material stay outside candidate execution and provider context.

# Architecture

## M0 implementation

`fixtures/transaction_envelope` owns the V1 and V2 ASGI app factories, OpenAPI snapshots, original consumer tests and reference patches. V2 adds an envelope around the same ordered transaction records. The regression fixtures reuse the V2 response schema and each changes one behavioral expectation. Response specifications describe representation while `oracle/intent.json` records expected business outcomes separately.

The outer Pytest suite makes a fresh temporary copy of the two consumer tests for each matrix row. It applies a fixed reference patch when specified and launches Pytest with an explicit fixture variant and its own configuration. It checks the exit code, exact test inventory and JUnit pass or assertion outcome. Service contract checks run separately and compare HTTP responses with the saved specs and intent data. The subprocess sees the local fixture source and is limited to trusted, checked-in material.

`src/contractguard` reserves the core package for M1. The M0 workflow only installs locked dependencies, runs Ruff and mypy, and executes the fixture and independent checks.

## Planned pipeline

```mermaid
flowchart LR
  Inputs["Registered inputs"] --> Analysis["Validated specs, diff, baseline and impact"]
  Analysis --> Approval["Explicit change approval"]
  Approval --> Proposal["Scoped repair strategy"]
  Proposal --> Policy["Patch policy"]
  Policy --> Verify["Isolated tests and independent gates"]
  Verify --> Evidence["Checks, fingerprints and disposition"]
  Evidence --> Review["Human review and export"]
  Oracle["Protected intent and regression fixtures"] --> Verify
```

M1 will load a registered manifest, validate and fingerprint inputs, invoke the local oasdiff CLI, and map typed changes and baseline failures to likely affected tests. The adapter will own the upstream JSON schema and exit handling. ContractGuard will own stable change IDs and explicit representation mappings.

M2 will keep policy, execution and intent checks behind separate interfaces. The candidate runs in an isolated test process that can reach only the fixture service through a dedicated internal channel. The service and oracle run outside the candidate process. The candidate workspace will be created from a validated file allowlist and discarded per attempt. A trusted controller will capture evidence and require every gate to pass before sending a candidate to review.

M3 adds the provider adapter, bounded coordinator and CLI. M5 wraps the same core with the control plane, durable jobs and review UI. The repair provider receives scoped context through the trusted controller. Job credentials, deployment services and protected evaluation material stay outside candidate execution and provider context.

# Threat model

## Assets and trust boundaries

Protected M0 inputs are both OpenAPI snapshots, service and mutant code, the original consumer suite and its configuration, both reference patches, the intent file, and the acceptance harness under `tests/integration`. Keep these inputs outside the repair write scope. Review intentional changes to these files as changes to trusted evidence. The M0 fixture is development data. A frozen held-out evaluation will have a separate registry and label set.

Repository files, contract descriptions, test logs and model output are untrusted when they enter the future repair pipeline. The trusted controller owns input registration, approval, execution and evidence. A proposer receives a limited view and returns a structured patch. A reviewer controls export of a verified candidate.

## Threats and controls

| Threat | M0 boundary | Required later control |
| --- | --- | --- |
| Tests pass after losing a meaningful behavioral assertion | The weak patch and wrong-ID fixture reproduce masking. The correct reference patch fails at the identity assertion. The independent intent checks validate the fixture and each regression. | Require structural policy, healthy baseline, target and full suite, independent intent, candidate kills of required mutants, and complete evidence. Missing or contradictory evidence blocks verification. |
| Candidate overwrites source, tests outside scope or evidence | Only fixed patches are applied to disposable copies. The acceptance harness and original inputs are trusted local files. | Resolve registered paths safely, allowlist payload files, reject traversal, symlinks, binaries and protected targets. Apply to a new workspace and pin candidate, input and policy versions. |
| Candidate code reads secrets, modifies the host or reaches external services | Local subprocesses execute only repository-authored fixture tests and reference patches. Tests use an in-process ASGI client and a minimal subprocess environment. | Use a disposable non-root runner with read-only base, dropped capabilities, no new privileges, tight resource and output limits, and no credentials, sensitive mounts or Docker socket. Prove isolation and cleanup before executing generated code. |
| Candidate learns regression labels or reads service internals | Fixture variants and labels are intentionally visible to the trusted development harness. | Keep oracle, labels, mutant-selection signals and service internals outside the candidate process and provider payload. Expose one fixture endpoint for a run. Verify only the necessary fixture traffic is reachable and host and external egress are denied. |
| Untrusted input makes tools fetch remote specs or follow local references | Saved specs use internal component references and the probe takes local file paths. | Validate and bound specs before calling tools, reject external references and path escapes, and deny egress during analysis of user-controlled input. |
| Prompt injection broadens scope or extracts protected data | M0 has no provider integration. | Treat prompt inputs as data, enforce authority and approval in the controller, minimize context, redact evidence, and separate provider credentials from execution. |
| Stale approval, failed run or CI credential exposure | CI uses a read-only token, no credential persistence and no secret or deployment job. No candidate or deployment state exists in M0. | Bind approval to the candidate hash and input revision. Block success on runner errors and cancellation. Fence worker finalization and keep CI and deployment trust separate. |

The M0 subprocess is a test harness for trusted sources and shares the host's filesystem permissions. The MVP supports registered fixtures in a private local environment. A passing curated mutation set bounds the verification claim to the covered behaviors.

## M1 analysis controls

The registry accepts a fixed fixture ID. Manifests carry an exact SHA-256 pin for every registered file. Reads are bounded to 256 KiB per file, use directory-relative opens that reject symlinks, and require regular files. Analysis stages use the verified byte snapshot, which prevents a later file edit from changing only one stage's inputs. A trusted maintainer controls manifest changes and the executable fixture allowlist.

The spec loader rejects unsupported versions, malformed JSON or YAML, duplicate keys, aliases, alternate reference resolution and pointers outside the document. oasdiff receives canonical JSON from a disposable workspace with an explicit empty config, external references disabled, and fetching and publishing disabled. Timeouts, inconsistent exits and invalid tool output are infrastructure failures. These controls limit the data and work that reach the native tool. M2 owns enforced execution isolation.

The V1/V2 Pytest subprocesses carry an explicit environment and a fixed runner. Their import paths include the engine and staged fixture execution files, and their workspace omits the oracle. The parent reconciles exits, phases and the registered test inventory. Setup failures, missing evidence, unexpected collection changes and skipped tests block actionable analysis. Logs are bounded for the registered synthetic fixture. The local subprocesses retain host-account permissions, so this path remains restricted to registered trusted code.

## M2 candidate boundary

The trusted local controller alone reaches the Docker Unix socket. The service and suite each run with the none network driver, uid 65534, read-only root and input payloads, default seccomp, dropped capabilities and no new privileges. An ephemeral named volume exposes one Unix socket. The suite mounts the volume read-only and receives its tests and trusted runner code. The service has its own payload. Oracle expectations remain in the controller, and the suite receives neither mutant-selection arguments nor service code.

Each container has a one-CPU quota, 192 MiB memory with zero extra swap, a 32-process limit and a 16 MiB scratch tmpfs. The controller checks cgroup limits and observed isolation before accepting evidence, caps subprocess output, and applies a 15-second Docker command deadline within a 120-second runner budget. Cleanup has its own deadlines and removes only per-attempt resources. Timeout, cleanup failure or incomplete evidence blocks verification.

The patch gate admits the exact authorized one-line transformation. The digest-pinned weak reference is a specific trusted diagnostic whose structural failure has already been recorded. The Unix socket connects registered synthetic fixtures, and the Pytest evidence frame is evaluated under this constrained-code model. Docker, the local administrator, the runner recipe, the registered fixture and the test harness are trusted. A hard controller or daemon stop can interrupt cleanup, and the controller labels its resources for local inspection. General-purpose third-party code and stronger crash recovery remain outside this runner's scope.

## M3 provider and financial boundary

DeepSeek receives an allowlisted synthetic consumer test and a narrow contract fragment only after fresh local approval. Prompt injection in source or model output grants no added authority. The current schema accepts a change ID, one original line, one replacement line and optional advisory confidence. A unique exact match inside the approved test is required. The controller owns path resolution and diff generation. M2 admits only the pinned one-line edit, then performs independent verification. Absent or contradictory provider evidence fails closed. The suite container retains its network-disabled and read-only boundary, with no key, ledger or prompt data.

The controller owns the local live policy, TLS transport and SQLite write lock. Key and prompt data use a bounded stdin pipe. The transport has a fixed destination, disables redirects, configuration-file overrides and implicit retries, and discards raw provider errors and reasoning. Live discloses only the checked-in synthetic test revision. Persisted telemetry holds allowlisted metadata. Replay retention is explicit and captures only independently verified structured edits. The local operator, repository checkout, control process and ledger are trusted.

Each live attempt reserves the peak uncached input and maximum output cost before dispatch, against persistent ceilings. Missing usage, timeouts and crashes retain conservative exposure. A higher-than-reserved or unpriced usage outcome halts automatic live reservations. The stop file can block future requests between attempts. Deleting or replacing the SQLite database can defeat persistence, so protect and back up the operator-managed ledger. Application limits exclude activity from other clients sharing a DeepSeek key. Hosted CI and ordinary checks use offline modes.

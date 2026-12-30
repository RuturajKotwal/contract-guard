# ContractGuard operating instructions

- Before implementation, read [PROJECT.md](PROJECT.md) in full, then [STATUS.md](STATUS.md), [TODO.md](TODO.md) and [DECISIONS.md](DECISIONS.md). Inspect the current diff and tests and preserve existing changes.
- Work autonomously inside the explicitly approved milestone. Update TODO and STATUS after material progress. Record consequential decisions and observed checks. Stop at milestone closure.
- Keep this repository independent. Use newly authored code and fixtures, third-party packages and official documentation. Treat the thesis as historical research context. Do not inspect or reuse earlier personal source, tests, prompts, CI or artifacts.
- Treat original specs, services, tests, reference patches, independent oracles, regression fixtures and evaluation labels as protected evidence. Keep them out of repair write scope and keep oracle contents, mutations and holdout labels out of proposal context. Changes to trusted evidence require explicit approval and rationale.
- Keep required gates fail-closed. Missing evidence, an unexpected failure or a passing test in isolation cannot establish correctness. Preserve acceptance tests and benchmark requirements.
- Run only registered, trusted fixtures on the host. Candidate-generated code requires the M2 isolation and verification gate. Never give a model direct execution or write authority.
- Local implementation and checks within the approved milestone are authorized. Paid provider calls, cloud provisioning, external deployment, public exposure, commits and pushes require explicit authorization.
- Use `make check` and `make smoke` for milestone checks. M1 integration tests use pinned oasdiff from `make tools` or the trusted `OASDIFF` override. Record observed results, skipped checks and remaining risks.
- Use `make runner-image` and `make verify-smoke` for the M2 Docker gate. Keep it separate from host tests and require real isolation, mutation and cleanup evidence for milestone closure.
- Keep M3 checks offline. Use mock or replay for automated runs. Live DeepSeek access requires separate budget authorization, explicit runtime opt-in, an initialized usage ledger and the live kill switch cleared.

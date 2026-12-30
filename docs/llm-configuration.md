# M3 model configuration

## Execution modes

| Mode | Behavior |
| --- | --- |
| `mock` | Default LLM mode. `--mock-case correct\|weak` selects a deterministic simulated response. Usage is labeled simulated. |
| `replay` | `--replay FILE` reproduces an admitted proposal from a previous run. Model, prompt version, fixture revision and context must match. |
| `live` | One approved transaction-envelope repair may send a request to DeepSeek. Requires explicit live opt-in and a persistent ledger. |
| Deterministic strategy | `--strategy deterministic` uses the M2 rule and produces a comparable M3 run report. |

The default model is `deepseek-flash`. The priced alternative is `deepseek-v4-pro`. Curl executes a fixed HTTPS request with a hard process deadline, a bounded response, and redirects, proxies and built-in retries disabled. The key comes from `DEEPSEEK_API_KEY` and is passed to the subprocess on stdin. The verified development machine used curl 8.14.1. [curl options](https://curl.se/docs/manpage.html)

The gateway sends model parameters, the change ID, approved method and route, old and new response shapes and envelope field, a normalized list-shape failure, and the original affected transaction consumer test. The live disclosure allowlist pins the reviewed synthetic test source. A source change requires a new disclosure review. The authorized repository path, reference patches, oracle expectations, service code, raw failure logs and mutant details stay local.

## Limits

Use `--limits FILE` with a strict JSON object. Omitted values use the table defaults. Budgets use integer USD nanodollars. For example, 1,000,000 nanodollars is $0.001.

| JSON field | Default |
| --- | ---: |
| `total_nano` | 1,000,000,000 ($1.00) |
| `daily_nano` | 250,000,000 ($0.25 per UTC day) |
| `run_nano` | 20,000,000 ($0.02 per repair) |
| `input_tokens` | 8,000 |
| `output_tokens` | 2,048 |
| `attempts` | 2 |
| `concurrent` | 1 |
| `timeout_seconds` | 60 |
| `thinking` | false |

Monetary, token, attempt and timeout overrides may lower the defaults. Explicit concurrency configuration can allow up to four local in-flight requests. The ledger freezes its monetary, attempt and concurrency ceilings at `budget-init`. Each command is subject to the tighter value. The one-call smoke command requires one attempt, concurrency one and disabled thinking.

For live setup after approval, `budget-init` initializes `artifacts/usage/m3.sqlite3` once. `budget-init --limits FILE` applies a tighter persistent profile. `budget` shows remaining local exposure. Preserve this ledger across restarts and backups. Pending reservations retain their full amount and concurrency slot after a controller crash. A stale pending row or a ledger halted by unexpected usage requires operator review. Missing, invalid and already-initialized ledgers fail closed. Keep simulated accounting in disposable databases.

The gateway estimates input using UTF-8 bytes and 256 framing tokens. It then reserves the entire configured input limit at the peak uncached rate and the full output cap at the peak output rate. DeepSeek documents no input limit parameter for this request, so the input bound is an application estimate. Reports distinguish reserved amounts, estimates based on provider-reported cache and token counts, and ambiguous accounting. Missing usage and uncertain transport outcomes retain the full reservation. Usage above the configured bounds blocks the proposal and halts live reservations. Only selected transient HTTP failures can be retried, with a new reservation and short bounded pacing. This is application-level accounting and uses peak rates throughout. Provider invoices and other consumers of the same key are outside its view.

The [versioned pricing snapshot](../src/contractguard/llm/pricing.json) was verified on **2026-12-30**. The official peak rates per million Flash tokens were $0.006 cached input, $0.30 uncached input and $1.20 output. The live gateway rejects an unavailable model or a snapshot older than 30 days. [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing/) · [Cache usage](https://api-docs.deepseek.com/guides/kv_cache/) · [Error codes](https://api-docs.deepseek.com/quick_start/error_codes/)

## Live access and emergency stop

Live requires an approved change, `--mode live --allow-live` (or the explicit live smoke command), `CONTRACTGUARD_LIVE_ENABLED=1`, `CONTRACTGUARD_LIVE_KILL_SWITCH=0`, a key supplied through the process environment and an initialized budget. CI rejects live mode. `.env.example` provides placeholders for local configuration. Load real credentials through the operator's secret mechanism and keep them out of source, command arguments and reports.

Set the kill switch to `1` or create `artifacts/usage/STOP_LIVE` to stop new transfers. The file is checked before each reservation and again before dispatch. An in-flight transfer remains subject to its deadline. Check the versioned report and ledger after a timeout before deciding on another run.

## Evidence and replay

`run` stores a versioned report and a structured event stream under its run ID in `artifacts/runs/`. Events correlate mode, pricing and prompt versions, request IDs, token usage, expense estimates, HTTP classifications and gate outcomes. Aggregate cost and token metrics from `request_finished` events and separate simulated data by mode. A provider transport attempt is an application observation. It can fail before DeepSeek receives it.

`--record-replay` retains the validated original and replacement lines only after independent verification. Replay format 2 binds the edit to the model, prompt and input context. Format 1 diff replays fail with `incompatible_replay_schema`. Generate a fresh offline replay or inspect the original report to review its historical evidence. Reports retain the canonical review diff after policy admission. Rejected provider text, authorization headers, raw prompts and reasoning are outside the stored format. Single-fixture mock and replay outcomes measure pipeline behavior.

## Historical live smoke with the v1 diff interface

On 2026-12-30 the owner authorized one `deepseek-flash` request with thinking disabled, zero retries, concurrency one and a 60-second timeout. The input estimate was 1,645 tokens against a 2,048-token limit. The request set `max_tokens` to 768 and used the scoped synthetic context described above. The ledger reserved **$0.001536** before dispatch.

DeepSeek returned HTTP 200 and finish reason `stop` in 0.869 seconds. It reported zero cached input tokens, 391 uncached input tokens and 119 output tokens. The ledger reconciled to **$0.0002601** at peak rates and released **$0.0012759**. The ledger values are application estimates. The provider invoice was outside this check.

The response passed schema validation. M2 rejected it with `patch_scope` because the diff headers failed the exact authorized-path check. The candidate did not reach isolated execution or the oracle and mutation gates. No retry occurred, and the shared `artifacts/usage/STOP_LIVE` file was restored. The [sanitized artifacts](../artifacts/m3/live-smoke/) contain the original preflight evidence, report, events and ledger snapshot. This single smoke measures transport, accounting and rejection behavior on one fixture.

## Authorized live smoke with the v2 structured-edit interface

On 2026-12-30 the owner authorized one `deepseek-flash` call using prompt `envelope-edit-v2` and response schema `2`. Thinking was disabled. The limits were 2,048 input tokens, 768 output tokens, concurrency one, a 60-second timeout and zero retries. Preflight estimated 1,713 input tokens for the reviewed synthetic context. The ledger reserved **$0.001536** before dispatch.

DeepSeek returned HTTP 200 and finish reason `stop` in 0.668 seconds. It reported zero cached input tokens, 403 uncached input tokens and 80 output tokens. The ledger reconciled to **$0.0002169** at peak rates and released **$0.0013191**. The preserved two-call ledger totals **$0.0004770** in application estimates. The shared stop file was restored.

The response passed schema validation. The original line matched uniquely in the approved test, and the controller built the canonical diff, which matched the deterministic patch. All 11 M2 gates passed in 5.858 seconds, including the independent intent check, targeted and full suites, isolation and cleanup. The candidate killed both required mutants and reached `verified_candidate`. The earlier v1 call had passed schema validation and stopped before execution at the diff-header gate. Each interface was exercised once on the same fixture. [V2 sanitized outcome and gate results](../artifacts/m3/structured-edit/live-smoke/outcome.json)

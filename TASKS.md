# EarnPilot — TASKS.md

## Current status
Development branch: `earnpilot`
Original trading bot backup: `backup/signal-bot-before-earnpilot-2026-12-26`
Original `main` branch remains unchanged.

## Completed
- [x] Create pre-rewrite backup branch from original `main`.
- [x] Create isolated `earnpilot` development branch.
- [x] Replace project README and runtime entrypoint for EarnPilot.
- [x] Remove old trading runtime, journal, Docker Compose and Python dependency files from EarnPilot branch; preserve them on backup branch.
- [x] Add Cloudflare Worker Telegram webhook backend.
- [x] Add D1 schema for users, tasks, earnings ledger and payouts.
- [x] Add task lifecycle and payout reconciliation commands.
- [x] Add owner-only management command guard.
- [x] Add idempotent task earning ledger constraint.
- [x] Add idempotent payout ledger constraint.
- [x] Add domain and Worker endpoint tests.
- [x] Add SQLite/D1 schema integrity and idempotency test.
- [x] Add GitHub Actions CI workflow.
- [x] Add secret-gated manual Cloudflare deployment workflow and webhook registration.
- [x] Confirm first CI workflow run completed successfully (domain tests).

## In progress / next
- [x] Add OpenAI-compatible FreeLLMAPI client with configurable endpoint/model, bearer authentication and safe failure handling.
- [x] Add owner-only `/analyze ID` command that returns a factual task review and draft response; it never submits work or claims platform availability.
- [x] Add tests for FreeLLMAPI endpoint construction, routed-model reporting, missing credentials and upstream errors.
- [x] Extend Cloudflare deployment workflow to accept optional `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` secrets without exposing them in logs.
- [ ] Deploy FreeLLMAPI on a verified zero-cost persistent host and configure at least one permitted provider key/model; current Railway project has nonzero metered usage, so no new billable service was created.
- [ ] Configure FreeLLMAPI secrets in Cloudflare only after a live gateway endpoint and unified API key exist.
- [ ] Verify `/analyze ID` against a real FreeLLMAPI response and record the actual model returned by the gateway.
- [x] Add a fail-closed `/ready` endpoint that verifies the D1 binding and all required tables.
- [x] Gate production deployment on both Worker liveness (`/health`) and database/schema readiness (`/ready`).
- [x] Add regression tests for missing D1 binding, incomplete schema and database query failures.
- [x] Add safe recovery SQL preparation: offline validation and INSERT-only SQL generation without D1 connection or mutation.
- [x] Add recovery tests for dependency order, SQL escaping, truncation, unknown columns and broken foreign keys.
- [x] Execute generated INSERT-only SQL in a fresh isolated SQLite recovery database; verify every table row count, foreign keys and SQLite integrity without touching production.
- [x] Add `/task ID` detailed task inspection for status, reward rate, timestamps, links and notes.
- [x] Add `/canceltask ID` with a strict available-only transition; started/submitted work cannot be cancelled through this command.
- [x] Add `/history [N]` for recent financial ledger entries, capped at 50 rows.
- [x] Add `/payouts` to inspect payout status, method, reference and timestamps.
- [x] Expand `/balance` to separate confirmed earnings, completed payouts, reserved requests and spendable balance by currency.
- [x] Review payout reconciliation edge cases: validate `/sent` IDs, enforce a conditional requested → sent transition, preserve reservations, and verify repeated transitions are no-ops.
- [x] Fix `/balance` currency enumeration so payout-only currencies and their reserved amounts are visible.
- [x] Add regression coverage for payout transition idempotency and payout-only balance currencies.
- [x] Execute generated recovery SQL in isolated SQLite tests, including SQL-injection-shaped text values, dependency ordering, row counts, FK checks and integrity checks.
- [x] Harden payout input boundaries: reject control characters and oversized payout methods/references before database mutation; add webhook-level regression tests.
- [x] Make malformed JSON and invalid private-message update IDs permanent 400 responses; add regression tests.
- [x] Verify D1 claim failures return 500 before command execution so Telegram retries safely.
- [x] Verify Telegram reply failures retain the deduplication claim and retries cannot replay the command.
- [x] Document webhook retry semantics and the safe manual recovery path.
- [ ] Add command-level task lifecycle tests for /new, /starttask, /submit, /approve and /reject.
- [x] Add owner-only Telegram dashboard with daily confirmed earnings, active tasks, pending reviews and pending payouts.
- [x] Register the owner Telegram account on first authorized /start.
- [x] Add configurable task filters and sort tasks by reward per minute.
- [x] Restrict /start dashboard access to the configured owner.
- [x] Correct platform status text: no live marketplace connectors are falsely reported as connected.
- [x] Confirm CI passed for dashboard/filter/platform-status changes (commit `351a739`).
- [x] Confirm payout-reservation regression test passes (commit `91d9ff8`).
- [x] Confirm CI passes for webhook security, atomic task approval, positive task reward schema, task lifecycle SQL tests and private-chat security (`a3632be`, `ae45bc`, `298338b`, `092327d`).
- [x] Restrict owner command processing to private Telegram chats.
- [x] Require a payout reference/txid before recording receipt and check the atomic status update result.
- [x] Restrict task submission to `in_progress` status only.
- [x] Enforce strictly positive task rewards at the D1 schema level.
- [x] Add database lifecycle regression tests for available → in_progress → submitted → approved and invalid transitions.
- [x] Fix escaped line breaks in the platform status Telegram message.
- [x] Confirm CI passes for the newest group-chat rejection regression test (`5de80bc`).
- [ ] Validate full D1 schema against SQLite/D1.
- [ ] Create Cloudflare D1 database and apply schema.
- [ ] Configure Worker secrets: Telegram token, owner Telegram ID, webhook secret.
- [ ] Deploy Worker and verify /health.
- [ ] Register Telegram webhook and verify /start.
- [ ] Verify owner-only command access with the actual owner account.
- [x] Make task approval a single atomic D1 batch; prevent repeat approval/duplicate accrual on concurrent requests.
- [ ] Test task lifecycle end-to-end against deployed D1 and Telegram.
- [x] Add atomic payout reservation: requested/sent payouts reduce available confirmed balance; prevent overdraw at request time.
- [x] Add regression coverage for insufficient balance and reservation release after payout receipt.
- [ ] Test payout lifecycle against a live wallet and reconcile actual receipt.
- [x] Add platform eligibility notes and configurable task filters.
- [x] Add owner-only JSON export for users, tasks, ledger, payouts and settings; document retention policy and preserve financial history.
- [x] Read all exported business tables through one D1 batch transaction to avoid cross-table time skew in a backup.
- [x] Add offline, non-destructive JSON backup validator using an isolated SQLite database; reject truncated exports, unknown columns and broken foreign keys.
- [x] Add validator regression tests to CI; verify backups without touching production D1.
- [x] Harden manual Cloudflare deployment: validate secret formats and D1 binding, serialize releases, verify Worker health, and check Telegram webhook registration response.
- [x] Add CI regression checks for deployment workflow safeguards.
- [x] Research official API scope and worker automation restrictions for Yandex Tasks, UNU and SproutGigs.
- [x] Keep Yandex Tasks performer automation disabled: its offer prohibits scripts/robots unless the specific task explicitly permits them.
- [x] Keep SproutGigs task execution human-only: its proof integrity standards prohibit bots, scripts and AI agents acting on the freelancer's behalf.
- [x] Confirm UNU API docs are buyer-side only; get_tasks returns tasks created by the account owner, not worker opportunities.
- [x] Confirm SproutGigs API/MCP read-only endpoints cover buyer balances/jobs/tasks and public seller Gigs, not the freelancer's available paid-job feed.
- [x] Add no automatic worker-account login or task execution; these marketplaces require human actions and platform rules.
- [ ] Find and validate a documented, permitted source of worker-side opportunities before implementing scheduled discovery; do not scrape private pages.
- [ ] Add Uzbekistan-specific eligibility and payout-method verification per platform.
- [ ] Perform end-to-end test with a real permitted task and a small withdrawal.

- [x] Add durable Telegram `update_id` deduplication to prevent repeated webhook deliveries from replaying commands.
- [x] Add 30-day retention cleanup for processed Telegram update IDs.
- [x] Add regression tests for duplicate webhook delivery and unique update IDs in D1/SQLite.
- [x] Confirm CI passes for webhook idempotency changes (run 80, commit `2a619c8`).
- [x] Keep deduplication claims after command errors to avoid replaying a D1 mutation when Telegram message delivery fails; owner can retry the command explicitly.

- [x] Add `/cancelpayout ID` for safe cancellation of payout requests before funds are sent; sent payouts cannot be cancelled through this command.
- [x] Verify that failed/cancelled payout requests release reserved balance without creating a payout debit (CI run 83 passed).

## Rules and acceptance criteria
- Never automate posting ratings/reviews, solving paid tasks, task submission, CAPTCHA, account login, or bypass platform restrictions.
- Never store platform passwords, OTPs, recovery codes, or payment secrets.
- An earning is confirmed only after the platform balance shows the credit.
- A payout is received only after the owner independently verifies the money arrived.
- No paid hosting or paid APIs without explicit approval.
- Do not merge EarnPilot into `main` until CI and end-to-end acceptance pass.

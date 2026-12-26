# EarnPilot

EarnPilot is a Telegram-based personal work and payout tracker for Yandex Tasks, UNU and SproutGigs. The original trading signal bot is preserved on a dedicated backup branch and is not part of this application.

## What this application does
- Records task opportunities the owner finds on each platform.
- Shows daily confirmed earnings, active tasks, pending reviews and payouts.
- Sorts stored tasks by reward per minute and configurable filters.
- Restricts the dashboard and management commands to the configured owner.
- Tracks available, in-progress, submitted, accepted and rejected states.
- Records earnings only after the owner verifies the platform credited them.
- Tracks payout requests separately from money actually received.
- Calculates estimated reward per minute for prioritization.
- Provides owner-only Telegram commands and a Cloudflare D1 ledger.
- Exposes `/health` for process liveness and `/ready` for D1 binding/schema readiness; deployment is rejected unless both checks pass.
- Deduplicates Telegram webhook deliveries by `update_id`; old delivery IDs are cleaned up after 30 days.

## What it deliberately does not do
It does not log into task-platform accounts, scrape private account pages, auto-click tasks, write or publish reviews, submit proof, solve CAPTCHAs, or bypass platform restrictions. Yandex Tasks and SproutGigs restrict automated task execution; platform-specific rules take precedence. Human execution and submission remain with the account holder. Read-only automation may be added only through an official, permitted API. UNU's published API is for buyers managing their own campaigns; it does not expose the worker-side task search. SproutGigs' documented API exposes buyer-side jobs/tasks and public Gigs, not the freelancer job feed. Neither is currently a valid worker-task discovery connector.

## Telegram commands
- `/start`, `/help`
- `/dashboard`, `/today` — daily owner dashboard
- `/filters`, `/setfilters rate_RUB_per_minute | max_minutes` — task filtering
- `/platforms`
- `/analyze ID` — optional FreeLLMAPI analysis of a recorded task and a draft reply; never submits it automatically
- `/new platform | title | amount | currency | minutes | URL`
- `/tasks`
- `/task ID` — detailed task card with status, reward, estimated rate, links and notes
- `/canceltask ID` — cancel only an unstarted `available` task
- `/history [N]` — latest financial ledger operations (1–50, default 10)
- `/payouts` — payout requests, methods, references and current statuses
- `/starttask ID`
- `/submit ID | evidence URL | note`
- `/approve ID` — only after verifying acceptance and credit on the platform
- `/reject ID`
- `/balance` — confirmed earnings, received payouts, reserved requests and available balance by currency
- `/payout platform | amount | currency | method` — method is limited to 80 characters and rejects control characters
- `/sent ID` — mark a requested payout as sent using a validated ID; its balance reservation remains active until `/received`
- `/cancelpayout ID` — cancel a payout request before it has been sent
- `/received ID | transaction reference` — only after money actually arrives; reference is limited to 200 characters and rejects control characters
- `/stats`
- `/export` — owner-only JSON backup sent to the private Telegram chat (max 10,000 rows per table; exports larger than 45 MB are blocked)
- `/retention` — explains retention and backup policy

Platform names: `yandex_tasks`, `unu`, `sproutgigs` (aliases: Yandex Tasks, UNU, SproutGigs). None of these marketplace connectors is currently live; `/platforms` reports this explicitly. Daily totals are based only on tasks marked approved after platform-side confirmation.

## Cloudflare deployment
1. Create a Cloudflare D1 database named `earnpilot`.
2. Apply `schema.sql` in the D1 SQL console.
3. Replace the placeholder `database_id` in `wrangler.toml`.
4. Deploy the Worker using Cloudflare Workers dashboard or Wrangler.
5. Add Worker secrets: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `OWNER_TELEGRAM_ID`.
6. Optional AI gateway: set `LLM_BASE_URL` to your FreeLLMAPI `/v1` base URL, `LLM_API_KEY` to its unified bearer token, and `LLM_MODEL` (default `auto`). The `/analyze ID` command uses the OpenAI-compatible `/chat/completions` route. If these values are absent, task tracking remains available and AI analysis is explicitly disabled.
7. FreeLLMAPI itself must be deployed separately and have at least one working provider key/model configured. Do not treat the gateway catalog as proof that a model is free or currently reachable.
8. Register Telegram webhook at `https://YOUR-WORKER.workers.dev/telegram/webhook`, passing the same webhook secret.
9. Check `https://YOUR-WORKER.workers.dev/health` for liveness and `https://YOUR-WORKER.workers.dev/ready` for database/schema readiness.

Secrets are never committed to GitHub. An optional secret-gated GitHub Actions deployment workflow is available at Actions -> Deploy EarnPilot to Cloudflare Workers. Before running it, add these repository Actions secrets: CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_D1_DATABASE_ID, TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET, OWNER_TELEGRAM_ID, TELEGRAM_WEBHOOK_URL. TELEGRAM_WEBHOOK_URL must be the full Worker URL ending in /telegram/webhook. The workflow validates secret formats and the D1 binding, applies the D1 schema, writes Worker secrets, deploys the Worker, checks `/health`, and verifies Telegram's `setWebhook` API response. Production deployments are serialized to prevent overlapping releases. It is manual-trigger only and will not deploy until the account secrets are configured.

## Backup, validation and recovery preparation
Use `/export` in the owner's private Telegram chat to receive a JSON export of users, tasks, ledger, payouts and settings. The export is a recovery reference, not an automatic database restore. It reads all business tables in one D1 batch transaction. Validate it offline with `python3 scripts/validate_backup.py earnpilot-backup.json --schema schema.sql`.

Prepare a reviewed recovery SQL file with `python3 scripts/prepare_restore.py earnpilot-backup.json --schema schema.sql --output restore.sql`. This validates the backup against the current schema in an isolated in-memory SQLite database, checks foreign keys and integrity, then emits INSERT-only SQL in dependency order. It never connects to D1 or executes SQL. Truncated exports, unknown columns and broken references are rejected. The operational `processed_updates` table is intentionally excluded.

**Recovery safety:** use only a newly-created, empty, isolated recovery database with the matching schema. Inspect the generated SQL and expected row counts before importing. Never run it against production or a database containing existing records. INSERT constraints fail on colliding records rather than overwriting them. The CI recovery test executes the generated SQL only against a newly-created temporary SQLite database, then compares exact row counts and runs `PRAGMA foreign_key_check` and `PRAGMA integrity_check`. It includes SQL-injection-shaped strings to verify they remain inert data. Preparing or testing an isolated import does not mean that a production import or recovery has occurred.

Store backups securely because they contain account identifiers and financial/task records. Processed Telegram update IDs older than 30 days are cleaned up; task and financial records are not automatically deleted.

## Tests
Node.js 22+: `npm test`.

## Backup and development
- Original source backup: `backup/signal-bot-before-earnpilot-2026-12-26`
- EarnPilot development branch: `earnpilot`
- Progress checklist: `TASKS.md`


### Telegram webhook retry behavior

Private-message updates must include a valid non-negative integer `update_id`; malformed JSON and invalid update IDs receive a permanent HTTP 400 response. Temporary D1 failures return HTTP 500 before command execution so Telegram can retry. Once an update is claimed, the claim is retained even if sending the Telegram reply fails: a retry is acknowledged as a duplicate to avoid replaying a command that may already have changed the database. In that case, inspect the bot state and retry the command manually if needed.

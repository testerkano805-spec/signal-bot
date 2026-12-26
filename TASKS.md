# EarnPilot — TASKS.md

## Project status
- [x] Preserve original signal-bot source on backup branch.
- [x] Create isolated `earnpilot` development branch.
- [x] Add initial Cloudflare Worker Telegram webhook backend.
- [x] Add D1 schema for users, tasks, earnings ledger and payouts.
- [x] Add three platform identifiers and manual task workflow.
- [x] Add basic domain tests and CI workflow.
- [ ] Run tests and fix any failures.
- [ ] Create Cloudflare D1 database and apply schema.
- [ ] Configure Cloudflare Worker secrets (Telegram token, owner ID, webhook secret).
- [ ] Deploy Worker and verify /health.
- [ ] Register Telegram webhook and verify /start.
- [ ] Verify owner-only command access.
- [ ] Test task lifecycle: available -> in_progress -> submitted -> approved/rejected.
- [ ] Test duplicate approval protection and financial ledger integrity.
- [ ] Add payout lifecycle and reconcile real wallet receipts.
- [ ] Add platform-specific rule/eligibility notes and user-configurable filters.
- [ ] Add export/backup and retention controls.
- [ ] Add approved official API integrations only where the platform permits them.
- [ ] Perform end-to-end test with a real, permitted task and a small withdrawal.

## Non-negotiable safety and correctness
- Never automate posting ratings/reviews, solving paid tasks, account login, CAPTCHA, or bypassing platform restrictions.
- Never store platform passwords, OTPs, recovery codes, or payment secrets in this app.
- An earning is confirmed only after the platform balance shows it; a payout is received only after the wallet/bank receipt is independently checked by the owner.
- No paid hosting or APIs without explicit approval.
- Existing trading code is retained in the backup branch and is not used by EarnPilot.

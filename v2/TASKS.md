# Trade Echo Telegram UI — TASKS

## Implemented in code
- [x] Isolated V2 package on branch trade-intelligence-v2; legacy main branch preserved.
- [x] Added 35 transparent strategy rule families and evidence-based NO_TRADE gate.
- [x] Added historical bootstrap scenario engine and Asia/Tashkent clock.
- [x] Added CCXT adapters for Kraken and Coinbase Exchange plus Yahoo Finance adapter.
- [x] Added candle validation, timestamp alignment, median-price deviation checks, and consensus statuses.
- [x] Changed BTC/USD provider collection to concurrent requests.
- [x] Added opt-in live integration check requiring three valid providers and CONFIRMED consensus.
- [x] Added scheduled and manually triggerable GitHub Actions live-check job.
- [x] Added Pillow PNG signal-card renderer with BUY/SELL, ticker/timeframe, evidence score, R:R, candles, EMA20, ENTRY, SL and TP zones.
- [x] Added fail-closed V2 signal gates for trend, ATR% volatility, R:R, news veto, and three-source consensus.
- [x] Added Telegram photo-delivery helper.
- [x] Wired the V2 dark PNG renderer into the legacy Telegram supervisor, retaining the legacy card as fallback.
- [x] Added a fail-closed supervisor guard: no signal without a per-symbol CONFIRMED three-source consensus report.
- [x] Made volatility, entry, risk, and RSS news availability mandatory gates in the legacy supervisor.
- [x] Raised the legacy evidence threshold to 70 and minimum scalp R:R to 1.8.
- [x] Added one bounded retry for transient provider fetch failures and a 12-second Yahoo request timeout.
- [x] Added the dark TRADE ECHO monthly dashboard template with daily calendar, weekly P/L, four metrics, and truthful empty states.
- [x] Added private local JSON import/export for verified journal records.
- [x] Served the dashboard from the existing aiohttp service at `/journal`.
- [x] Retained legacy supervisor watchdog, health reporting, and Render self-ping loops.
- [x] Added tests for strict vetoes, empty input, and PNG output.\n- [x] Added a generated dark-glass visual card renderer for Telegram menu and feature screens.\n- [x] Added a startup generator that writes eight PNG previews to assets/previews/.\n- [x] Replaced the Telegram command list with /start and /menu only.\n- [x] Removed legacy supervisor text-command handlers and unused managed-account command methods.\n- [x] Added FX pair selection, swap, amount input state, and Frankfurter reference-rate conversion.\n- [x] Added Telegram getMe identity verification and startup username logging.\n- [x] Added Render Blueprint and protected TELEGRAM_TOKEN environment template.\n- [x] Replaced the /start and /menu plain-text landing response with a two-column inline visual menu.\n- [x] Added callback navigation for profile, signals, calculator, analytics, pricing, settings, and help screens.\n- [x] Added actionable signal/history/stats/status/settings callbacks and preserved legacy slash commands.\n- [x] Added honest unavailable-state messages for FX rates, payment processing, paid plans, and referrals; no fake rates or billing claims.

## Verification not yet confirmed
- [ ] Run and confirm GitHub Actions unit-test results after the latest refactor and UI commits.\n- [ ] Verify real Telegram getMe, /start, callbacks, and photo delivery after TELEGRAM_TOKEN is configured.
- [ ] Run and confirm a live GitHub Actions check with three valid providers and aligned candles.
- [ ] Validate concurrent timeout behavior, provider health, and reconnect/backoff against live endpoints.
- [ ] Calibrate price-deviation tolerance separately for each instrument and trading session.

## Integration still required
- [x] Add per-symbol three-provider collection to the legacy scanner using Binance, Kraken, and Coinbase Exchange; unsupported or unaligned pairs fail closed.
- [ ] Wire the V2 strict pipeline into the live supervisor after the per-symbol collector is available.
- [ ] Connect the TRADE ECHO dashboard to authenticated persistent trade records; do not expose private P/L publicly.\n- [x] Add real FX reference-rate provider and validated currency conversion workflow (Frankfurter; indicative rates, not executable exchange quotes).\n- [ ] Add billing provider, subscription entitlement checks, and secure payment callbacks before enabling paid plans.\n- [ ] Add referral attribution and anti-abuse rules before enabling referral rewards.\n- [ ] Verify Telegram /menu and every callback with the deployed bot token and a real Telegram chat.
- [ ] Add independent timeframe candle series to the signal pipeline.
- [ ] Add economic calendar/news ingestion and impact veto rules.
- [ ] Add chronological walk-forward and out-of-sample backtesting with fees, spread, slippage, and conservative same-candle SL/TP handling.
- [ ] Add persistent PostgreSQL storage, idempotent signal tracking, TP/SL settlement, and screenshot upload.
- [ ] Verify heartbeat, provider recovery, and health endpoints under a sustained live run; complete Render deployment configuration.
- [ ] Verify Render deployment only after access and service status are available.

## Release gates
- No real-money order execution in V2 research release.
- Evidence score is not a win probability.
- No signal when data are stale, providers disagree, required evidence is missing, or a news/event veto is active.
- Never claim a test, live feed, deployment, or Telegram response unless actually verified.

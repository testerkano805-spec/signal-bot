# Trade Intelligence Bot V2 — TASKS

## Completed
- [x] Isolated V2 package on branch trade-intelligence-v2; legacy main branch preserved.
- [x] Added 35 transparent strategy rule families and evidence-based NO_TRADE gate.
- [x] Added historical bootstrap scenario engine and Asia/Tashkent clock.
- [x] Added CCXT adapters for Kraken and Coinbase Exchange plus Yahoo Finance adapter.
- [x] Added candle validation, timestamp alignment, median-price deviation checks, and consensus statuses.
- [x] Added deterministic unit tests for provider validation and consensus.
- [x] Changed BTC/USD collection to concurrent provider requests.
- [x] Added opt-in live integration check requiring all three providers and CONFIRMED consensus.
- [x] Added scheduled and manually triggerable GitHub Actions live-check job.

## Pending verification and next tasks
- [ ] Confirm a successful GitHub Actions unit-test run on this branch.
- [ ] Confirm a successful live GitHub Actions run with three valid providers and aligned candles.
- [ ] Calibrate provider deviation tolerances per instrument and session using observed data.
- [ ] Add provider health metrics, retry/backoff, and explicit timeout handling tests.
- [ ] Add multi-timeframe strategy inputs.
- [ ] Add economic calendar/news ingestion and impact veto rules.
- [ ] Add chronological walk-forward and out-of-sample backtesting with fees, spread, slippage, and conservative same-candle SL/TP handling.
- [ ] Add scenario engine regime segmentation and calibration diagnostics; report distributions, not fabricated probabilities.
- [ ] Add Telegram commands and image-based signal cards.
- [ ] Add persistent database, idempotent signal tracking, TP/SL settlement, and audit trail.
- [ ] Add TRADE ECHO-style web journal and screenshot upload.
- [ ] Add FX converter with source timestamp and fallback policy.
- [ ] Add deployment configuration, health checks, heartbeat, and reconnect monitoring.
- [ ] Verify Render deployment only after access and service status are available.

## Release gates
- No real-money order execution in V2 research release.
- Never call evidence score a win probability.
- No signal when data are stale, providers disagree, required evidence is missing, or a news/event veto is active.
- Never claim a test, live feed, deployment, or Telegram response unless actually verified.

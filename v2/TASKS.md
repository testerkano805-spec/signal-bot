# Trade Intelligence Bot V2 — TASKS

## Completed in this branch
- [x] Created isolated branch trade-intelligence-v2; existing main branch was not modified.
- [x] Added V2 analysis package under v2/ without replacing legacy project files.
- [x] Added 35 transparent strategy rule families.
- [x] Added evidence-consensus gate with NO_TRADE blockers.
- [x] Added historical bootstrap scenario engine.
- [x] Added Asia/Tashkent timezone utility.
- [x] Added initial unit tests; local run: 10 passed, 0 failed.
- [x] Added environment template with blank secret placeholders only.

## Next engineering tasks
- [x] Added CCXT and Yahoo Finance OHLCV adapters with strict structural validation.\n- [x] Added Kraken + Coinbase Exchange + Yahoo BTC/USD source profile with canonical symbol normalization.\n- [x] Added aligned-candle median deviation checks and CONFIRMED / DISAGREEMENT / INSUFFICIENT outcomes.\n- [x] Added stale fetch, stale candle, duplicate timestamp, OHLC bounds, gap, source uniqueness and timestamp alignment rejection.\n- [x] Added deterministic provider-consensus unit tests.\n- [ ] Run GitHub Actions and verify live provider API reachability / source timestamp alignment; this environment has not yet confirmed a real-time fetch.
- [ ] Connect at least three legally accessible market-data sources; keep MT5 as a separate terminal/bridge integration and do not label TradingView as a data feed without a supported API.
- [ ] Add cross-source price consistency checks and provider health status.
- [ ] Add real multi-timeframe strategy inputs; remove proxy labels once separate timeframe candles are supplied.
- [ ] Add event/news calendar ingestion and impact veto rules.
- [ ] Add chronological walk-forward and out-of-sample backtesting with fees, spread, slippage, and conservative same-candle SL/TP handling.
- [ ] Add scenario engine regime segmentation and calibration diagnostics; report distributions, not a single fabricated probability.
- [ ] Add Telegram bot commands, signal cards, subscriptions, and user settings.
- [ ] Add persistent PostgreSQL storage, idempotent signal tracking, TP/SL/timeout settlement, and audit trail.
- [ ] Add trade journal web app and screenshot upload; OCR/vision must be explicitly validated before extracting numbers.
- [ ] Add FX converter with source timestamp and fallback policy.
- [ ] Add deployment configuration and health checks; verify actual 24/7 uptime only after deployment.
- [ ] Add Render deployment after the Render connection is confirmed; otherwise keep deployment instructions and environment placeholders.
- [ ] Add integration tests and operational monitoring.

## Release gates
- No real-money order execution in V2 research release.
- Never call evidence score a win probability.
- No signal when data are stale, providers disagree materially, required strategy evidence is missing, or news/event veto is active.
- Never claim an integration, test, deployment, or live bot response unless it was actually verified.

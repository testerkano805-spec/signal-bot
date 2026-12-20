# Trade Intelligence Bot — V2 Core

Evidence-first trading research system. This initial commit contains an independently testable analysis core only; it is not yet a live Telegram bot or deployed service.

## Current scope
- 35 transparent strategy rule families (not 35 proven profitable strategies).
- A 0–100 evidence-consensus score. It is not a win probability.
- NO_TRADE whenever vote count, conflict, ATR, or evidence threshold fails.
- Historical bootstrap scenario engine with reproducible seed and quantile ranges.
- Asia/Tashkent timezone conversion.

## Important limitations
- Strategy families are hypotheses and can be correlated; 35 rules do not mean 35 independent confirmations.
- Scenario resampling does not know future events, regime changes, spreads, slippage, or broker execution.
- No MT5 or TradingView feed is connected yet. MT5 requires a separately designed bridge/terminal integration; TradingView does not provide a general free official market-data API for arbitrary use.
- No live signals, profitability claims, or 24/7 operation are claimed until market adapters, chronological/out-of-sample validation, tracking, and deployment are implemented and verified.

## Tests
From the repository root run: cd v2 && python -m unittest discover -s tests -v

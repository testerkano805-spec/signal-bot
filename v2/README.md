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

## Market-data validation (step 1)
- CCXT adapter: selectable exchange OHLCV, with a sample BTC/USD profile for Kraken and Coinbase Exchange.
- Yahoo Finance adapter: indicative research candles; not a broker execution quote.
- The sample profile compares three independent endpoints (Kraken, Coinbase Exchange, Yahoo Finance) on a canonical BTC/USD symbol.
- `providers.consensus` rejects malformed OHLCV, duplicate/out-of-order timestamps, excessive candle gaps, stale fetches, stale closed candles, symbol/timeframe mismatches, and unaligned candle timestamps.
- The report is `CONFIRMED`, `DISAGREEMENT`, or `INSUFFICIENT`. Only CONFIRMED can pass the data-quality gate; it is not a trade direction.
- Live provider reachability and timestamp alignment have not yet been verified in this environment. The code and deterministic tests are committed; no real quote or live consensus is claimed.

Example integration:
```python
from trade_intelligence.providers.source_profiles import fetch_btc_usd_consensus

result = fetch_btc_usd_consensus(timeframe="1h")
print(result.report)
print(result.failures)
```

Yahoo Finance is an indicative research source and may be delayed, rate-limited, or incomplete. Do not treat it as an execution price. For symbols other than BTC/USD, define an explicit per-provider symbol map and verify that all quotes use the same base/quote convention before comparison.

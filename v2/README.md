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


## Signal cards and TRADE ECHO journal

- `trade_intelligence.rendering.render_signal_card(signal, candles, timeframe)` creates a dark PNG with BUY/SELL, ticker/timeframe, evidence score, R:R, candles, EMA20, ENTRY, SL and TP zones.
- `trade_intelligence.pipeline.evaluate_strict_signal(..., SignalGuards(...))` fails closed unless trend, ATR% volatility band, minimum R:R, news clearance, and three-provider consensus are all valid. Unknown news status must be passed as `news_clear=False`.
- The displayed confidence is a strategy evidence score, not a probability of profit or win rate.
- `trade_intelligence.telegram_delivery.deliver_signal_photo(...)` sends the PNG using the existing Telegram object's `send_photo` method.
- `journal/echo.html` is the dark TRADE ECHO monthly dashboard. It shows verified trades only when supplied through `window.TRADE_ECHO_DATA`; without a connected journal API it deliberately displays empty values rather than invented P/L.
- No live broker verification, Telegram delivery, or journal API connection is claimed by these files alone.

### Example strict gate call

```python
from trade_intelligence.pipeline import SignalGuards, evaluate_strict_signal

signal = evaluate_strict_signal(
    "BTC/USDT", "1h", candles,
    SignalGuards(
        consensus_status="CONFIRMED",
        news_clear=True,  # only True after a successful calendar/news check
        minimum_rr=1.8,
        minimum_volatility_pct=0.10,
        maximum_volatility_pct=5.0,
    ),
)
if signal.direction in ("BUY", "SELL"):
    # Only now render and send the PNG card.
    ...
```


## Legacy Telegram supervisor integration
The existing `bot/supervisor.py` now sends the dark V2 PNG card through its existing Telegram `send_photo` transport, with the previous chart retained as a fallback. Signal evaluation is fail-closed: a scanned symbol must carry an explicit per-symbol `consensus_report.status == "CONFIRMED"`; the current Binance-only scanner does not supply that report, so it will not emit signals until the live multi-provider bridge is wired. This is intentional and prevents single-source signals from bypassing the new rule.

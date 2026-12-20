"""CCXT OHLCV adapter. Exchange and market must be explicitly selected."""
from datetime import datetime, timezone
import ccxt
from ..models import Candle
from .consensus import MarketSeries, validate_candles, timeframe_seconds

class CcxtProvider:
    def __init__(self, exchange_id: str, *, timeout_ms: int = 12000):
        if exchange_id not in ccxt.exchanges:
            raise ValueError(f"Unsupported CCXT exchange: {exchange_id}")
        exchange_cls = getattr(ccxt, exchange_id)
        self.exchange = exchange_cls({"enableRateLimit": True, "timeout": timeout_ms})
        self.name = f"ccxt:{exchange_id}"

    def fetch(self, symbol: str, timeframe: str = "1h", limit: int = 250) -> MarketSeries:
        if limit < 30 or limit > 1000:
            raise ValueError("limit must be between 30 and 1000")
        rows = self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        now = datetime.now(timezone.utc)
        seconds = timeframe_seconds(timeframe)
        candles = []
        for ts, op, hi, lo, close, volume in rows:
            opened = datetime.fromtimestamp(ts/1000, timezone.utc)
            # Drop the still-forming candle: only fully closed bars enter analysis.
            if (now-opened).total_seconds() < seconds:
                continue
            candles.append(Candle(opened, float(op), float(hi), float(lo), float(close), float(volume or 0)))
        checked = validate_candles(candles, now=now, timeframe=timeframe)
        return MarketSeries(self.name, symbol, timeframe, checked, now)

    def close(self):
        close = getattr(self.exchange, "close", None)
        if close:
            return close()

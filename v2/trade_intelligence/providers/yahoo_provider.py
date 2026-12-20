"""Yahoo Finance adapter for indicative research data, not broker execution quotes."""
from datetime import datetime, timezone
import yfinance as yf
from ..models import Candle
from .consensus import MarketSeries, validate_candles, timeframe_seconds

class YahooFinanceProvider:
    name = "yahoo-finance"

    def fetch(self, symbol: str, timeframe: str = "1h", period: str = "60d") -> MarketSeries:
        interval = {"1m":"1m","5m":"5m","15m":"15m","30m":"30m","1h":"60m","1d":"1d"}.get(timeframe)
        if interval is None:
            raise ValueError(f"Yahoo interval unsupported by adapter: {timeframe}")
        now = datetime.now(timezone.utc)
        frame = yf.download(symbol, period=period, interval=interval, auto_adjust=False,
                            progress=False, threads=False, timeout=12)
        if frame is None or frame.empty:
            raise ValueError("Yahoo Finance returned no candles")
        if hasattr(frame.columns, "nlevels") and frame.columns.nlevels > 1:
            frame.columns = frame.columns.get_level_values(0)
        candles = []
        for stamp, row in frame.iterrows():
            dt = stamp.to_pydatetime()
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            dt = dt.astimezone(timezone.utc)
            if (now-dt).total_seconds() < timeframe_seconds(timeframe):
                continue
            volume = row.get("Volume", 0)
            candles.append(Candle(dt, float(row["Open"]), float(row["High"]),
                                  float(row["Low"]), float(row["Close"]),
                                  float(volume) if volume == volume else 0.0))
        checked = validate_candles(candles, now=now, timeframe=timeframe)
        return MarketSeries(self.name, symbol, timeframe, checked, now)

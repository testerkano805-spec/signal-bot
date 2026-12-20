"""Optional public market-data adapters. Network access is not exercised by unit tests."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Protocol
from .models import Candle

class MarketDataProvider(Protocol):
    async def fetch_candles(self, symbol: str, timeframe: str, limit: int = 500) -> list[Candle]: ...

def _validate_candles(candles: list[Candle], minimum: int = 30) -> list[Candle]:
    if len(candles) < minimum:
        raise ValueError(f"Only {len(candles)} candles received; minimum is {minimum}")
    ordered = sorted(candles, key=lambda x: x.timestamp)
    if len({x.timestamp for x in ordered}) != len(ordered):
        raise ValueError("Duplicate candle timestamps")
    for c in ordered:
        if min(c.open, c.high, c.low, c.close) <= 0:
            raise ValueError("Non-positive OHLC value")
        if c.high < max(c.open, c.close, c.low) or c.low > min(c.open, c.close, c.high):
            raise ValueError("Invalid OHLC range")
    return ordered

class CcxtProvider:
    """Public OHLCV adapter for a CCXT exchange such as Kraken or Binance."""
    def __init__(self, exchange_id: str):
        self.exchange_id = exchange_id
        self.exchange = None

    async def connect(self):
        try:
            import ccxt.async_support as ccxt
        except ImportError as exc:
            raise RuntimeError("Install ccxt to use exchange data adapters") from exc
        exchange_class = getattr(ccxt, self.exchange_id, None)
        if exchange_class is None:
            raise ValueError(f"Unsupported CCXT exchange: {self.exchange_id}")
        self.exchange = exchange_class({"enableRateLimit": True})
        await self.exchange.load_markets()
        return self

    async def fetch_candles(self, symbol: str, timeframe: str, limit: int = 500) -> list[Candle]:
        if self.exchange is None:
            await self.connect()
        rows = await self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        candles = [Candle(datetime.fromtimestamp(row[0]/1000, tz=timezone.utc),
                          float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5] or 0))
                   for row in rows]
        return _validate_candles(candles)

    async def close(self):
        if self.exchange is not None:
            await self.exchange.close()
            self.exchange = None

class YahooFinanceProvider:
    """Indicative Yahoo Finance adapter; not a broker execution-price source."""
    async def fetch_candles(self, symbol: str, timeframe: str, limit: int = 500) -> list[Candle]:
        try:
            import asyncio
            import yfinance as yf
        except ImportError as exc:
            raise RuntimeError("Install yfinance to use Yahoo Finance data") from exc

        def load():
            interval_map = {"5m":"5m", "15m":"15m", "1h":"60m", "1d":"1d"}
            if timeframe not in interval_map:
                raise ValueError(f"Unsupported Yahoo interval: {timeframe}")
            frame = yf.download(symbol, period="60d" if timeframe != "1d" else "2y",
                                interval=interval_map[timeframe], auto_adjust=False,
                                progress=False, threads=False)
            if frame.empty:
                return []
            if getattr(frame.columns, "nlevels", 1) > 1:
                frame.columns = frame.columns.get_level_values(0)
            result=[]
            for ts, row in frame.tail(limit).iterrows():
                stamp = ts.to_pydatetime()
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                result.append(Candle(stamp.astimezone(timezone.utc), float(row["Open"]),
                                     float(row["High"]), float(row["Low"]), float(row["Close"]),
                                     float(row.get("Volume", 0) or 0)))
            return result
        return _validate_candles(await asyncio.to_thread(load))

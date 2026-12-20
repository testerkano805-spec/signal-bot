"""Cross-provider validation for aligned, closed market candles."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from statistics import median
from math import isfinite
from typing import Iterable
from ..models import Candle

@dataclass(frozen=True)
class MarketSeries:
    provider: str
    symbol: str
    timeframe: str
    candles: tuple[Candle, ...]
    fetched_at: datetime

@dataclass(frozen=True)
class ProviderCheck:
    provider: str
    valid: bool
    reason: str
    candle_count: int
    latest_timestamp: str | None

@dataclass(frozen=True)
class Deviation:
    provider: str
    close: float
    deviation_pct: float

@dataclass(frozen=True)
class ConsensusReport:
    status: str
    symbol: str
    timeframe: str
    aligned_timestamp: str | None
    reference_price: float | None
    max_deviation_pct: float | None
    deviations: tuple[Deviation, ...]
    checks: tuple[ProviderCheck, ...]
    reasons: tuple[str, ...]

def timeframe_seconds(tf: str) -> int:
    units = {"m":60, "h":3600, "d":86400, "w":604800}
    try:
        return int(tf[:-1]) * units[tf[-1]]
    except (ValueError, KeyError, IndexError):
        raise ValueError(f"Unsupported timeframe: {tf}")

def validate_candles(candles: Iterable[Candle], *, now: datetime | None = None,
                     timeframe: str = "1h", min_count: int = 30,
                     max_gap_bars: int = 3) -> tuple[Candle, ...]:
    rows = tuple(candles)
    if len(rows) < min_count:
        raise ValueError(f"insufficient candles: {len(rows)} < {min_count}")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    seconds = timeframe_seconds(timeframe)
    previous = None
    for c in rows:
        if c.timestamp.tzinfo is None:
            raise ValueError("candle timestamp must be timezone-aware")
        vals = (c.open, c.high, c.low, c.close, c.volume)
        if not all(isfinite(float(v)) for v in vals):
            raise ValueError("non-finite OHLCV value")
        if min(c.open, c.high, c.low, c.close) <= 0:
            raise ValueError("price must be positive")
        if c.volume < 0:
            raise ValueError("volume cannot be negative")
        if c.high < max(c.open, c.close, c.low) or c.low > min(c.open, c.close, c.high):
            raise ValueError("invalid OHLC bounds")
        if c.timestamp > now:
            raise ValueError("future candle timestamp")
        if previous is not None:
            delta = (c.timestamp - previous).total_seconds()
            if delta <= 0:
                raise ValueError("timestamps must be strictly increasing and unique")
            if delta > seconds * max_gap_bars:
                raise ValueError(f"candle gap exceeds {max_gap_bars} bars")
        previous = c.timestamp
    closed_at = rows[-1].timestamp + timedelta(seconds=seconds)
    lag = (now - closed_at).total_seconds()
    if lag > seconds * 2:
        raise ValueError(f"latest closed candle is stale by {lag:.0f}s")
    return rows

def compare_sources(series: Iterable[MarketSeries], *, tolerance_pct: float = 0.15,
                    max_age_seconds: int | None = None,
                    now: datetime | None = None, min_sources: int = 2) -> ConsensusReport:
    """Compare the latest exactly aligned candle close across independent providers."""
    items = tuple(series)
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if tolerance_pct < 0:
        raise ValueError("tolerance_pct must be non-negative")
    if not items:
        return ConsensusReport("INSUFFICIENT", "", "", None, None, None, (), (), ("No providers supplied",))
    symbol, timeframe = items[0].symbol, items[0].timeframe
    names = [item.provider for item in items]
    if len(names) != len(set(names)):
        return ConsensusReport("INSUFFICIENT", symbol, timeframe, None, None, None, (), (),
                               ("Duplicate provider names are not independent confirmations",))
    checks, accepted = [], []
    age_limit = max_age_seconds if max_age_seconds is not None else timeframe_seconds(timeframe) * 2
    for item in items:
        reason, valid = "OK", True
        try:
            if item.symbol != symbol or item.timeframe != timeframe:
                raise ValueError("symbol/timeframe mismatch")
            if item.fetched_at.tzinfo is None:
                raise ValueError("fetch timestamp must be timezone-aware")
            age = (now - item.fetched_at).total_seconds()
            if age < -60:
                raise ValueError("fetch timestamp is in the future")
            if age > age_limit:
                raise ValueError(f"stale fetch: {age:.0f}s old; limit {age_limit}s")
            candles = validate_candles(item.candles, now=now, timeframe=timeframe)
            accepted.append((item, candles))
            latest = candles[-1].timestamp.isoformat()
        except ValueError as exc:
            valid, reason, latest = False, str(exc), None
        checks.append(ProviderCheck(item.provider, valid, reason, len(item.candles), latest))
    if len(accepted) < min_sources:
        return ConsensusReport("INSUFFICIENT", symbol, timeframe, None, None, None, (), tuple(checks),
                               (f"Only {len(accepted)} valid providers; need {min_sources}",))
    common = set(c.timestamp for c in accepted[0][1])
    for _, rows in accepted[1:]:
        common.intersection_update(c.timestamp for c in rows)
    if not common:
        return ConsensusReport("INSUFFICIENT", symbol, timeframe, None, None, None, (), tuple(checks),
                               ("No exactly aligned candle timestamps across valid providers",))
    aligned = max(common)
    prices = [(item.provider, next(c.close for c in rows if c.timestamp == aligned))
              for item, rows in accepted]
    reference = median(price for _, price in prices)
    deviations = tuple(Deviation(provider, price, abs(price-reference)/reference*100)
                       for provider, price in prices)
    maximum = max(d.deviation_pct for d in deviations)
    reasons = () if maximum <= tolerance_pct else (
        f"Maximum provider deviation {maximum:.4f}% exceeds tolerance {tolerance_pct:.4f}%",)
    status = "CONFIRMED" if not reasons else "DISAGREEMENT"
    return ConsensusReport(status, symbol, timeframe, aligned.isoformat(), reference,
                           maximum, deviations, tuple(checks), reasons)

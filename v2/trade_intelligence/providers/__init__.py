"""Provider contracts and strict OHLCV validation."""
from datetime import datetime, timezone
from typing import Iterable
from ..models import Candle
from .consensus import MarketSeries, ConsensusReport, compare_sources, validate_candles

def _validate_candles(candles: Iterable[Candle], *, now: datetime | None = None,
                      timeframe: str = "1h", min_count: int = 30) -> tuple[Candle, ...]:
    """Backward-compatible validation entry point used by provider tests."""
    return validate_candles(candles, now=now or datetime.now(timezone.utc),
                            timeframe=timeframe, min_count=min_count)

__all__ = ["MarketSeries", "ConsensusReport", "compare_sources",
           "validate_candles", "_validate_candles"]

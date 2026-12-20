from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Direction = Literal["BUY", "SELL", "NO_TRADE"]

@dataclass(frozen=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

@dataclass(frozen=True)
class StrategyVote:
    name: str
    direction: Direction
    strength: float
    reason: str

@dataclass
class Signal:
    symbol: str
    direction: Direction
    evidence_score: float
    votes: list[StrategyVote] = field(default_factory=list)
    entry: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    duration_minutes: int | None = None
    generated_at_utc: datetime | None = None
    blockers: list[str] = field(default_factory=list)
    timeframe: str = "1h"
    rr: float = 0.0

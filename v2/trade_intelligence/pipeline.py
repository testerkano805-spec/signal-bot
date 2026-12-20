"""Strict signal gates: every required external guard must explicitly pass."""
from dataclasses import dataclass
from datetime import datetime, timezone
from .engine import build_signal
from .indicators import atr, ema
from .models import Candle, Signal

@dataclass(frozen=True)
class SignalGuards:
    consensus_status: str
    news_clear: bool
    minimum_rr: float = 1.8
    minimum_volatility_pct: float = 0.10
    maximum_volatility_pct: float = 5.0

def evaluate_strict_signal(symbol: str, timeframe: str, candles: list[Candle],
                           guards: SignalGuards, minimum_score: float = 70.0) -> Signal:
    signal = build_signal(symbol, candles, minimum_score=minimum_score)
    blockers = list(signal.blockers)
    if signal.direction == "NO_TRADE":
        return signal
    closes = [c.close for c in candles]
    e20, e50 = ema(closes,20), ema(closes,50)
    if e20 is None or e50 is None:
        blockers.append("Trend filter unavailable: EMA20/EMA50")
    elif signal.direction == "BUY" and not (closes[-1] > e20 > e50):
        blockers.append("Trend filter failed for BUY: require close > EMA20 > EMA50")
    elif signal.direction == "SELL" and not (closes[-1] < e20 < e50):
        blockers.append("Trend filter failed for SELL: require close < EMA20 < EMA50")
    volatility=atr(candles)
    vol_pct=(volatility/closes[-1]*100) if volatility and closes[-1] else 0
    if not guards.minimum_volatility_pct <= vol_pct <= guards.maximum_volatility_pct:
        blockers.append(f"Volatility filter failed: ATR%={vol_pct:.3f}")
    if guards.consensus_status != "CONFIRMED":
        blockers.append(f"Market data consensus is {guards.consensus_status}, not CONFIRMED")
    if not guards.news_clear:
        blockers.append("News/event veto is active or calendar status is unknown")
    if signal.entry and signal.stop_loss and signal.take_profit:
        rr=abs(signal.take_profit-signal.entry)/abs(signal.entry-signal.stop_loss)
        if rr < guards.minimum_rr:
            blockers.append(f"R:R {rr:.2f} below minimum {guards.minimum_rr:.2f}")
    if blockers:
        return Signal(symbol,"NO_TRADE",signal.evidence_score,signal.votes,
                      generated_at_utc=datetime.now(timezone.utc),blockers=blockers)
    signal.timeframe=timeframe
    signal.rr=abs(signal.take_profit-signal.entry)/abs(signal.entry-signal.stop_loss)
    return signal

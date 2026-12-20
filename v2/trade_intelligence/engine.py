from collections import defaultdict
from datetime import datetime, timezone
from .indicators import atr
from .models import Candle, Signal
from .strategies import evaluate

def build_signal(symbol: str, candles: list[Candle], minimum_score: float = 70.0,
                 minimum_votes: int = 5, max_vote_conflict: float = .25) -> Signal:
    votes = evaluate(candles)
    weights = defaultdict(float)
    counts = defaultdict(int)
    for vote in votes:
        weights[vote.direction] += vote.strength
        counts[vote.direction] += 1
    total = weights["BUY"] + weights["SELL"]
    if not total:
        return Signal(symbol, "NO_TRADE", 0, votes, blockers=["Insufficient strategy evidence"])
    direction = "BUY" if weights["BUY"] > weights["SELL"] else "SELL"
    winning, losing = weights[direction], weights["SELL" if direction == "BUY" else "BUY"]
    score = 100 * winning / total
    blockers = []
    if counts[direction] < minimum_votes:
        blockers.append(f"Only {counts[direction]} agreeing votes; minimum is {minimum_votes}")
    if losing / total > max_vote_conflict:
        blockers.append("Strategy disagreement exceeds configured limit")
    if score < minimum_score:
        blockers.append(f"Evidence score {score:.1f}/100 is below threshold {minimum_score:.1f}")
    volatility = atr(candles)
    if volatility is None or volatility <= 0:
        blockers.append("ATR unavailable")
    if blockers:
        return Signal(symbol, "NO_TRADE", score, votes, blockers=blockers,
                      generated_at_utc=datetime.now(timezone.utc))
    entry = candles[-1].close
    risk = 1.5 * volatility
    stop = entry-risk if direction == "BUY" else entry+risk
    target = entry+2*risk if direction == "BUY" else entry-2*risk
    return Signal(symbol, direction, score, votes, entry, stop, target,
                  generated_at_utc=datetime.now(timezone.utc))

from math import sqrt
from .models import Candle

def ema(values: list[float], period: int) -> float | None:
    if len(values) < period or period < 1:
        return None
    alpha = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = alpha * value + (1 - alpha) * result
    return result

def rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) < period + 1:
        return None
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    gains = [max(x, 0.0) for x in changes[-period:]]
    losses = [max(-x, 0.0) for x in changes[-period:]]
    avg_gain, avg_loss = sum(gains) / period, sum(losses) / period
    if avg_loss == 0:
        return 100.0 if avg_gain else 50.0
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)

def atr(candles: list[Candle], period: int = 14) -> float | None:
    if len(candles) < period + 1:
        return None
    trs = []
    for prev, cur in zip(candles[-period-1:-1], candles[-period:]):
        trs.append(max(cur.high - cur.low, abs(cur.high - prev.close), abs(cur.low - prev.close)))
    return sum(trs) / len(trs)

def macd_histogram(values: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> float | None:
    if len(values) < slow + signal:
        return None
    line = []
    for i in range(slow, len(values) + 1):
        part = values[:i]
        line.append((ema(part, fast) or 0) - (ema(part, slow) or 0))
    sig = ema(line, signal)
    return None if sig is None else line[-1] - sig

def bollinger(values: list[float], period: int = 20, deviations: float = 2.0):
    if len(values) < period:
        return None
    window = values[-period:]
    mean = sum(window) / period
    variance = sum((x - mean) ** 2 for x in window) / period
    sd = sqrt(variance)
    return mean - deviations * sd, mean, mean + deviations * sd

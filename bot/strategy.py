"""Общая стратегия: и живые аналитики, и «машина времени» считают через одни и те же функции."""
import numpy as np
from . import indicators as I

WEIGHTS = {"trend": 0.30, "momentum": 0.22, "structure": 0.22, "volume": 0.12, "candles": 0.14}


def trend_series(b):
    c = b.c
    e20, e50, e200 = I.ema(c, 20), I.ema(c, 50), I.ema(c, 200)
    s = (np.sign(c - e50) + np.sign(e20 - e50) + np.sign(e50 - e200)) / 3
    s[:200] = 0
    return s


def momentum_series(b):
    c = b.c
    r = I.rsi(c)
    macd = I.ema(c, 12) - I.ema(c, 26)
    hist = macd - I.ema(macd, 9)
    a = np.maximum(I.atr(b.h, b.l, c), 1e-12)
    m = 0.5 * np.tanh(hist / a * 3) + 0.5 * np.tanh((r - 50) / 15)
    m = np.where(r > 78, m - 0.5, m)
    m = np.where(r < 22, m + 0.5, m)
    m = np.clip(m, -1, 1)
    m[:50] = 0
    return m


def structure_series(b):
    hi = np.nan_to_num(I.roll_max_prev(b.h, 20), nan=np.inf)
    lo = np.nan_to_num(I.roll_min_prev(b.l, 20), nan=-np.inf)
    c = b.c
    brk = np.where(c > hi, 1.0, np.where(c < lo, -1.0, 0.0))
    rng = np.where(np.isfinite(hi) & np.isfinite(lo), hi - lo, 0.0)
    pos = np.where(rng > 0, 2 * (c - np.where(np.isfinite(lo), lo, c)) / np.where(rng > 0, rng, 1) - 1, 0.0)
    s = np.where(brk != 0, brk, 0.3 * np.clip(pos, -1, 1))
    s[:21] = 0
    return s


def volume_series(b):
    avg = np.nan_to_num(I.sma(b.v, 20), nan=np.nan)
    rv = np.where(np.isfinite(avg) & (avg > 0), b.v / np.where(avg > 0, avg, 1), 1.0)
    raw = np.tanh(rv - 1) * np.sign(b.c - b.o)
    sm = np.nan_to_num(I.sma(raw, 3), nan=0.0)
    return sm


def candle_patterns(b):
    """Свечные паттерны. Возвращает (score по барам, название паттерна по барам)."""
    o, h, l, c = b.o, b.h, b.l, b.c
    n = len(c)
    a = I.atr(h, l, c)
    s = np.zeros(n)
    names = [""] * n
    for i in range(3, n):
        rng = max(h[i] - l[i], 1e-12)
        body = abs(c[i] - o[i])
        upw = h[i] - max(o[i], c[i])
        low = min(o[i], c[i]) - l[i]
        down = c[i - 3] > c[i - 1]
        up = c[i - 3] < c[i - 1]
        sc, nm = 0.0, ""
        if low >= 2 * body and upw <= 0.35 * rng and rng > 0.6 * a[i] and down:
            sc, nm = 0.7, "молот"
        elif upw >= 2 * body and low <= 0.35 * rng and rng > 0.6 * a[i] and up:
            sc, nm = -0.7, "падающая звезда"
        pb = abs(c[i - 1] - o[i - 1])
        if c[i - 1] < o[i - 1] and c[i] > o[i] and o[i] <= c[i - 1] and c[i] >= o[i - 1] and body > pb:
            sc, nm = 0.8, "бычье поглощение"
        elif c[i - 1] > o[i - 1] and c[i] < o[i] and o[i] >= c[i - 1] and c[i] <= o[i - 1] and body > pb:
            sc, nm = -0.8, "медвежье поглощение"
        b2 = abs(c[i - 2] - o[i - 2])
        if c[i - 2] < o[i - 2] and b2 > 0.6 * a[i] and pb < 0.35 * b2 and c[i] > o[i] and c[i] > (o[i - 2] + c[i - 2]) / 2:
            sc, nm = 0.9, "утренняя звезда"
        elif c[i - 2] > o[i - 2] and b2 > 0.6 * a[i] and pb < 0.35 * b2 and c[i] < o[i] and c[i] < (o[i - 2] + c[i - 2]) / 2:
            sc, nm = -0.9, "вечерняя звезда"
        if all(c[k] > o[k] for k in (i - 2, i - 1, i)) and c[i] > c[i - 1] > c[i - 2] and o[i] > o[i - 1] > o[i - 2]:
            sc, nm = 0.6, "три солдата"
        elif all(c[k] < o[k] for k in (i - 2, i - 1, i)) and c[i] < c[i - 1] < c[i - 2] and o[i] < o[i - 1] < o[i - 2]:
            sc, nm = -0.6, "три вороны"
        s[i], names[i] = sc, nm
    return s, names


def candles_series(b):
    s, _ = candle_patterns(b)
    return np.clip(s + 0.5 * np.roll(s, 1), -1, 1)      # паттерн «живёт» ещё один бар с половинной силой


def candle_name(b):
    _, names = candle_patterns(b)
    return names[-1] or names[-2]


SERIES = {
    "trend": trend_series,
    "momentum": momentum_series,
    "structure": structure_series,
    "volume": volume_series,
    "candles": candles_series,
}


def composite_series(b):
    return sum(WEIGHTS[k] * SERIES[k](b) for k in WEIGHTS)


def backtest(b, cfg):
    """«Машина времени»: прогоняет стратегию по истории пары. Возвращает [(side, R)]."""
    comp = composite_series(b)
    a = I.atr(b.h, b.l, b.c)
    n = len(b.c)
    thr = cfg.entry_threshold
    trades, i = [], 200
    rr_full = cfg.tp_atr / cfg.sl_atr
    while i < n - 2:
        s = comp[i]
        sd = 1 if s >= thr else (-1 if s <= -thr else 0)
        stop = cfg.sl_atr * a[i]
        if sd == 0 or stop <= 0:
            i += 1
            continue
        entry = b.o[i + 1]
        sl = entry - sd * stop
        tp = entry + sd * cfg.tp_atr * a[i]
        end = min(n, i + 1 + cfg.max_hold)
        j = i + 1
        r = None
        while j < end:
            hit_sl = b.l[j] <= sl if sd == 1 else b.h[j] >= sl
            hit_tp = b.h[j] >= tp if sd == 1 else b.l[j] <= tp
            if hit_sl:          # консервативно: стоп проверяем первым
                r = -1.0
                break
            if hit_tp:
                r = rr_full
                break
            j += 1
        if r is None:
            j = end - 1
            r = sd * (b.c[j] - entry) / stop
        r -= 2 * cfg.fee * entry / stop      # комиссии в R
        trades.append((sd, r, j - i))
        i = j + 1
    return trades


def summarize(trades):
    n = len(trades)
    if n == 0:
        return {"n": 0, "win": 0.0, "avg_r": 0.0, "pf": 0.0, "dd": 0.0, "hold_med": 0.0, "hold_p80": 0.0}
    rs = np.array([t[1] for t in trades], dtype=float)
    hb = np.array([t[2] for t in trades], dtype=float)
    wins = rs[rs > 0].sum()
    loss = -rs[rs < 0].sum()
    pf = min(wins / loss, 9.99) if loss > 0 else 9.99
    eq = np.cumsum(rs)
    dd = float((np.maximum.accumulate(eq) - eq).max())
    return {"n": n, "win": float((rs > 0).mean() * 100), "avg_r": float(rs.mean()), "pf": float(pf), "dd": dd,
            "hold_med": float(np.median(hb)), "hold_p80": float(np.percentile(hb, 80))}

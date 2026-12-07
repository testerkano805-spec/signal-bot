"""График сигнала: свечи, EMA20, вход, стоп-лосс и тейк-профит с зонами. Только Pillow (лёгкий, без matplotlib)."""
import io
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import indicators as I

W, H = 1100, 640
L, R, T, B = 20, 190, 78, 36
BG, GRID, TXT = (17, 21, 29), (38, 44, 56), (205, 211, 222)
UP, DN, GOLD = (38, 166, 154), (239, 83, 80), (240, 185, 11)


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:               # очень старый Pillow
        return ImageFont.load_default()


def _fmt(p):
    if p >= 100:
        return f"{p:,.2f}".replace(",", " ")
    return f"{p:.4f}" if p >= 1 else f"{p:.6f}"


def _dashed(d, x0, x1, y, color, width=2, dash=10, gap=7):
    x = x0
    while x < x1:
        d.line([(x, y), (min(x + dash, x1), y)], fill=color, width=width)
        x += dash + gap


def render_chart(s, n_bars=90):
    b = s.chart
    n = min(n_bars, len(b.c))
    o, h, l, c = (x[-n:] for x in (b.o, b.h, b.l, b.c))
    ema = I.ema(b.c, 20)[-n:]
    entry, sl, tp = s.entry, s.sl, s.tp
    now = float(c[-1])
    levels = [entry, sl, tp, now]
    lo = min(float(l.min()), *levels)
    hi = max(float(h.max()), *levels)
    pad = (hi - lo) * 0.06
    lo, hi = lo - pad, hi + pad
    py = lambda p: T + (hi - p) / (hi - lo) * (H - T - B)
    step = (W - L - R) / n
    px = lambda i: L + (i + 0.5) * step

    base = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(base)
    for k in range(6):                                         # сетка и шкала цен
        y = T + k * (H - T - B) / 5
        d.line([(L, y), (W - R, y)], fill=GRID, width=1)
        d.text((W - R + 8, y - 8), _fmt(hi - (hi - lo) * k / 5), font=_font(15), fill=(120, 128, 142))

    # зоны: прибыль (зелёная) и риск (красная)
    zone = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    zd = ImageDraw.Draw(zone)
    zd.rectangle([L, min(py(entry), py(tp)), W - R, max(py(entry), py(tp))], fill=UP + (46,))
    zd.rectangle([L, min(py(entry), py(sl)), W - R, max(py(entry), py(sl))], fill=DN + (46,))
    base = Image.alpha_composite(base, zone)
    d = ImageDraw.Draw(base)

    for i in range(n):                                         # свечи
        col = UP if c[i] >= o[i] else DN
        d.line([(px(i), py(h[i])), (px(i), py(l[i]))], fill=col, width=1)
        y0, y1 = sorted((py(o[i]), py(c[i])))
        d.rectangle([px(i) - step * 0.32, y0, px(i) + step * 0.32, max(y1, y0 + 1)], fill=col)
    d.line([(px(i), py(ema[i])) for i in range(n)], fill=GOLD, width=2)

    def line(price, color, label, dashed=False, width=3, box=None):
        y = py(price)
        (_dashed(d, L, W - R, y, color, width) if dashed else d.line([(L, y), (W - R, y)], fill=color, width=width))
        f = _font(17)
        bw = d.textlength(label, font=f) + 16
        d.rounded_rectangle([W - R + 4, y - 14, W - R + 4 + bw, y + 14], radius=6, fill=box or color)
        d.text((W - R + 12, y - 10), label, font=f, fill=(255, 255, 255))

    sp = abs(entry - sl) / entry * 100
    tpp = abs(tp - entry) / entry * 100
    line(tp, UP, f"TP {_fmt(tp)}  +{tpp:.2f}%")
    line(sl, DN, f"SL {_fmt(sl)}  -{sp:.2f}%")
    line(entry, (235, 238, 245), f"ENTRY {_fmt(entry)}", dashed=True, width=2, box=(84, 96, 124))
    if s.kind == "limit":
        _dashed(d, L, W - R, py(now), (120, 128, 142), 1, 4, 6)
        d.text((L + 6, py(now) - 18), f"now {_fmt(now)}", font=_font(14), fill=(150, 158, 172))

    side = "BUY" if s.side == 1 else "SELL"
    scalp = s.mode == "scalp"
    col = UP if s.side == 1 else DN
    d.rounded_rectangle([L, 16, L + 120, 58], radius=10, fill=col)
    d.text((L + 22, 24), side, font=_font(28), fill=(255, 255, 255))
    d.text((L + 140, 20), f"{s.symbol}  ·  {s.tf}", font=_font(30), fill=TXT)
    tag = "SCALPING" if scalp else "SIGNAL"
    d.text((L + 140, 52), f"{tag}  ·  confidence {s.conf:.0f}%  ·  R:R {s.rr:.2f}"
           + ("  ·  LIMIT ORDER" if s.kind == "limit" else "  ·  MARKET"), font=_font(16), fill=(150, 158, 172))
    d.text((L, H - 26), "EMA20 (yellow)  ·  green zone = profit, red zone = risk  ·  not financial advice",
           font=_font(14), fill=(100, 108, 122))
    buf = io.BytesIO()
    base.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()

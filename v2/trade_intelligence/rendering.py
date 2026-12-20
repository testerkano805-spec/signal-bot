"""Render a dark BUY/SELL signal card as PNG using Pillow only."""
from __future__ import annotations
from datetime import datetime, timezone
from io import BytesIO
from math import isfinite
from PIL import Image, ImageDraw, ImageFont
from .indicators import ema
from .models import Candle, Signal

W, H = 1440, 900
BG = (10, 15, 24); PANEL = (17, 24, 36); GRID = (36, 47, 64)
TEXT = (230, 237, 247); MUTED = (133, 148, 170)
GREEN = (31, 190, 132); RED = (235, 78, 91); YELLOW = (246, 195, 58)

def _font(size: int, bold: bool = False):
    candidates = (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else
                  ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    try:
        return ImageFont.truetype(candidates[0], size)
    except OSError:
        return ImageFont.load_default()

def _fmt(value: float) -> str:
    if abs(value) >= 1000: return f"{value:,.2f}"
    if abs(value) >= 1: return f"{value:.4f}"
    return f"{value:.6f}"

def _dashed(draw, x0, x1, y, fill, width=3, dash=12, gap=9):
    x = x0
    while x < x1:
        draw.line((x, y, min(x + dash, x1), y), fill=fill, width=width)
        x += dash + gap

def render_signal_card(signal: Signal, candles: list[Candle], timeframe: str = "1h",
                       market: str = "MARKET", bars: int = 90) -> bytes:
    """Return a PNG. NO_TRADE and malformed levels are intentionally rejected."""
    if signal.direction not in ("BUY", "SELL"):
        raise ValueError("A card can only be rendered for an approved BUY or SELL signal")
    if not candles or signal.entry is None or signal.stop_loss is None or signal.take_profit is None:
        raise ValueError("Signal levels and candles are required")
    entry, sl, tp = map(float, (signal.entry, signal.stop_loss, signal.take_profit))
    if not all(isfinite(x) and x > 0 for x in (entry, sl, tp)):
        raise ValueError("Signal prices must be finite and positive")
    buy = signal.direction == "BUY"
    if (buy and not sl < entry < tp) or ((not buy) and not tp < entry < sl):
        raise ValueError("SL/ENTRY/TP ordering does not match signal direction")
    calculated_rr = abs(tp-entry) / abs(entry-sl)
    rr = float(signal.rr) if signal.rr > 0 else calculated_rr
    if rr <= 0: raise ValueError("Invalid risk/reward")
    rows = candles[-bars:]
    closes = [float(c.close) for c in candles]
    ema_values = _ema_series(closes, 20)[-len(rows):]
    low = min(min(c.low for c in rows), sl, entry, tp)
    high = max(max(c.high for c in rows), sl, entry, tp)
    pad = max((high-low)*.08, abs(entry)*.0005)
    low, high = low-pad, high+pad
    left, right, top, bottom = 64, 1190, 175, 785
    y = lambda p: int(top + (high-p)/(high-low)*(bottom-top))
    step = (right-left)/len(rows)
    x = lambda i: int(left+(i+.5)*step)
    image = Image.new("RGB", (W,H), BG)
    d = ImageDraw.Draw(image)
    # Header and status pill.
    side_color = GREEN if buy else RED
    d.rounded_rectangle((64,42,245,112), radius=18, fill=side_color)
    d.text((93,57), signal.direction, font=_font(34,True), fill=(255,255,255))
    d.text((275,43), f"{signal.symbol}  ·  {timeframe}", font=_font(36,True), fill=TEXT)
    d.text((277,91), f"SIGNAL  ·  confidence {signal.evidence_score:.0f}%  ·  R:R {rr:.2f}  ·  {market}",
           font=_font(19), fill=MUTED)
    # Plot panel.
    d.rounded_rectangle((42,145,1398,826), radius=22, fill=PANEL)
    for k in range(6):
        yy = top + int(k*(bottom-top)/5)
        d.line((left,yy,right,yy), fill=GRID, width=1)
        price = high-(high-low)*k/5
        d.text((1210,yy-11),_fmt(price),font=_font(15),fill=MUTED)
    # Zones: green profit and red risk, clipped to plot bounds.
    profit_y, entry_y, risk_y = y(tp), y(entry), y(sl)
    d.rectangle((left,min(profit_y,entry_y),right,max(profit_y,entry_y)),fill=(17,75,62))
    d.rectangle((left,min(entry_y,risk_y),right,max(entry_y,risk_y)),fill=(83,35,48))
    # Candles and EMA.
    for i,c in enumerate(rows):
        color = GREEN if c.close >= c.open else RED
        xx=x(i); d.line((xx,y(c.high),xx,y(c.low)),fill=color,width=2)
        ya,yb=sorted((y(c.open),y(c.close)))
        d.rectangle((int(xx-step*.30),ya,int(xx+step*.30),max(ya+2,yb)),fill=color)
    points=[(x(i),y(v)) for i,v in enumerate(ema_values)]
    if len(points)>1: d.line(points,fill=YELLOW,width=4,joint="curve")
    # Levels.
    _dashed(d,left,right,entry_y,(235,240,248),3)
    d.line((left,profit_y,right,profit_y),fill=GREEN,width=3)
    d.line((left,risk_y,right,risk_y),fill=RED,width=3)
    risk_pct=abs(entry-sl)/entry*100; profit_pct=abs(tp-entry)/entry*100
    def tag(label, price, yy, color):
        suffix = f"  +{profit_pct:.2f}%" if label == "TP" else (f"  -{risk_pct:.2f}%" if label == "SL" else "")
        text=f"{label}  {_fmt(price)}{suffix}"
        d.rounded_rectangle((1000,yy-19,1370,yy+19),radius=9,fill=color)
        d.text((1014,yy-13),text,font=_font(16,True),fill=(255,255,255))
    tag("TP",tp,profit_y,GREEN); tag("ENTRY",entry,entry_y,(82,99,124)); tag("SL",sl,risk_y,RED)
    d.text((64,850),"EMA20 (yellow)  ·  green zone = profit, red zone = risk  ·  not financial advice",
           font=_font(16),fill=MUTED)
    out=BytesIO(); image.save(out,format="PNG",optimize=True)
    return out.getvalue()

def _ema_series(values, period):
    if len(values)<period: raise ValueError(f"At least {period} closes are required")
    alpha=2/(period+1); current=sum(values[:period])/period
    out=[None]*(period-1)+[current]
    for value in values[period:]:
        current=alpha*value+(1-alpha)*current; out.append(current)
    # Backfill initial points to keep the plotted series continuous.
    first=out[period-1]
    return [first if v is None else v for v in out]

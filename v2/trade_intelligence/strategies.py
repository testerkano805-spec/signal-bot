from .indicators import ema, rsi, macd_histogram, bollinger
from .models import Candle, StrategyVote

# 35 transparent rule families. These are research hypotheses, not 35 independently
# validated profitable systems.
STRATEGY_NAMES = [
    "EMA 9/21 crossover", "EMA 20/50 trend", "EMA 50/200 regime", "RSI momentum",
    "RSI mean reversion", "MACD crossover", "MACD zero-line", "Bollinger breakout",
    "Bollinger mean reversion", "Bollinger squeeze", "Donchian breakout 20",
    "Donchian breakout 55", "Price vs SMA 20", "Price vs SMA 50", "ROC momentum",
    "Three-bar momentum", "Five-bar momentum", "Inside-bar breakout", "Range expansion",
    "Close-location value", "Higher-high structure", "Lower-low structure", "Swing breakout",
    "Pullback to EMA 20", "Pullback to EMA 50", "ATR volatility expansion",
    "Gap continuation", "Volume-confirmed momentum", "Volume dry-up reversal",
    "Bullish engulfing", "Bearish engulfing", "Hammer reversal", "Shooting-star reversal",
    "Two-timeframe trend proxy", "Trend exhaustion"
]

def evaluate(candles: list[Candle]) -> list[StrategyVote]:
    if len(candles) < 200:
        return []
    c = [x.close for x in candles]
    last, prev = candles[-1], candles[-2]
    e9, e20, e21, e50, e200 = (ema(c, p) for p in (9, 20, 21, 50, 200))
    rv, mh, bb = rsi(c), macd_histogram(c), bollinger(c)
    votes: list[StrategyVote] = []

    def add(name, direction, strength, reason):
        if direction in ("BUY", "SELL"):
            votes.append(StrategyVote(name, direction, float(max(0, min(1, strength))), reason))

    up = last.close > prev.close
    trend_up = e20 > e50
    add(STRATEGY_NAMES[0], "BUY" if e9 > e21 else "SELL", .55, "EMA9 relative to EMA21")
    add(STRATEGY_NAMES[1], "BUY" if trend_up else "SELL", .65, "EMA20 relative to EMA50")
    add(STRATEGY_NAMES[2], "BUY" if c[-1] > e200 else "SELL", .6, "Close relative to EMA200")
    if rv is not None:
        if rv >= 55: add(STRATEGY_NAMES[3], "BUY", min(1, (rv-50)/30), f"RSI={rv:.1f}")
        elif rv <= 45: add(STRATEGY_NAMES[3], "SELL", min(1, (50-rv)/30), f"RSI={rv:.1f}")
        if rv <= 30: add(STRATEGY_NAMES[4], "BUY", .6, f"Oversold RSI={rv:.1f}")
        elif rv >= 70: add(STRATEGY_NAMES[4], "SELL", .6, f"Overbought RSI={rv:.1f}")
    if mh is not None:
        add(STRATEGY_NAMES[5], "BUY" if mh > 0 else "SELL", min(1, abs(mh)/(abs(c[-1])*.002)), f"MACD histogram={mh:.6g}")
        add(STRATEGY_NAMES[6], "BUY" if mh > 0 else "SELL", .5, "MACD histogram sign")
    if bb:
        lo, mid, hi = bb
        if last.close > hi: add(STRATEGY_NAMES[7], "BUY", .65, "Close above upper Bollinger band")
        elif last.close < lo: add(STRATEGY_NAMES[7], "SELL", .65, "Close below lower Bollinger band")
        if last.close < lo: add(STRATEGY_NAMES[8], "BUY", .55, "Close below lower band")
        elif last.close > hi: add(STRATEGY_NAMES[8], "SELL", .55, "Close above upper band")
        width = (hi-lo)/mid if mid else 0
        if width < .025: add(STRATEGY_NAMES[9], "BUY" if up else "SELL", .4, "Narrow Bollinger width; provisional direction")
    for idx, n in ((10,20),(11,55)):
        if len(c) > n:
            high, low = max(c[-n-1:-1]), min(c[-n-1:-1])
            if last.close > high: add(STRATEGY_NAMES[idx], "BUY", .7, f"Close broke {n}-bar high")
            elif last.close < low: add(STRATEGY_NAMES[idx], "SELL", .7, f"Close broke {n}-bar low")
    for idx, period in ((12,20),(13,50)):
        avg = sum(c[-period:])/period
        add(STRATEGY_NAMES[idx], "BUY" if last.close > avg else "SELL", .45, f"Close vs SMA{period}")
    for idx, n in ((14,10),(15,3),(16,5)):
        change = c[-1] - c[-n-1]
        if change: add(STRATEGY_NAMES[idx], "BUY" if change > 0 else "SELL", .45, f"{n}-bar price change")
    if last.high < prev.high and last.low > prev.low:
        add(STRATEGY_NAMES[17], "BUY" if up else "SELL", .4, "Inside bar; provisional direction only")
    prev_range, cur_range = prev.high-prev.low, last.high-last.low
    if prev_range and cur_range > 1.5*prev_range:
        add(STRATEGY_NAMES[18], "BUY" if up else "SELL", .5, "Range expansion")
    if cur_range:
        clv = ((last.close-last.low)-(last.high-last.close))/cur_range
        if abs(clv) > .5: add(STRATEGY_NAMES[19], "BUY" if clv>0 else "SELL", abs(clv), f"Close location={clv:.2f}")
    if last.high > max(x.high for x in candles[-6:-1]): add(STRATEGY_NAMES[20], "BUY", .6, "Higher high")
    if last.low < min(x.low for x in candles[-6:-1]): add(STRATEGY_NAMES[21], "SELL", .6, "Lower low")
    if last.close > max(x.high for x in candles[-21:-1]): add(STRATEGY_NAMES[22], "BUY", .7, "20-bar swing breakout")
    if abs(last.close-e20)/last.close < .002: add(STRATEGY_NAMES[23], "BUY" if trend_up else "SELL", .45, "Near EMA20 in prevailing trend")
    if abs(last.close-e50)/last.close < .003: add(STRATEGY_NAMES[24], "BUY" if trend_up else "SELL", .4, "Near EMA50 in prevailing trend")
    if cur_range > 2*max(1e-12, sum(x.high-x.low for x in candles[-15:-1])/14):
        add(STRATEGY_NAMES[25], "BUY" if up else "SELL", .45, "ATR-like range expansion")
    if last.open > prev.high: add(STRATEGY_NAMES[26], "BUY", .45, "Upward opening gap")
    if last.open < prev.low: add(STRATEGY_NAMES[26], "SELL", .45, "Downward opening gap")
    avg_vol = sum(x.volume for x in candles[-21:-1])/20
    if avg_vol and last.volume > 1.5*avg_vol and up: add(STRATEGY_NAMES[27], "BUY", .55, "High-volume up candle")
    elif avg_vol and last.volume > 1.5*avg_vol and not up: add(STRATEGY_NAMES[27], "SELL", .55, "High-volume down candle")
    elif avg_vol and last.volume < .5*avg_vol: add(STRATEGY_NAMES[28], "BUY" if trend_up else "SELL", .35, "Volume dry-up; trend context")
    body = abs(last.close-last.open)
    if last.close > last.open and prev.close < prev.open and last.close >= prev.open and last.open <= prev.close:
        add(STRATEGY_NAMES[29], "BUY", .7, "Bullish engulfing")
    if last.close < last.open and prev.close > prev.open and last.open >= prev.close and last.close <= prev.open:
        add(STRATEGY_NAMES[30], "SELL", .7, "Bearish engulfing")
    lower_wick = min(last.open,last.close)-last.low
    upper_wick = last.high-max(last.open,last.close)
    if lower_wick > 2*max(body,1e-12) and upper_wick < body: add(STRATEGY_NAMES[31], "BUY", .55, "Hammer-like candle")
    if upper_wick > 2*max(body,1e-12) and lower_wick < body: add(STRATEGY_NAMES[32], "SELL", .55, "Shooting-star-like candle")
    # EMA proxy only; true multi-timeframe confirmation requires separate candle series.
    if (last.close > e20) == (last.close > e50): add(STRATEGY_NAMES[33], "BUY" if last.close > e20 else "SELL", .4, "Same-direction EMA proxy, not separate timeframe data")
    if rv is not None and ((rv > 75 and trend_up) or (rv < 25 and not trend_up)):
        add(STRATEGY_NAMES[34], "SELL" if rv > 75 else "BUY", .4, "Extreme RSI against extended trend")
    return votes

"""Telegram delivery helper for approved V2 signal cards."""
from .models import Candle, Signal
from .rendering import render_signal_card

async def deliver_signal_photo(telegram, signal: Signal, candles: list[Candle],
                               timeframe: str = "1h", market: str = "MARKET",
                               chat_id: str | None = None) -> None:
    if signal.direction not in ("BUY", "SELL"):
        raise ValueError("Refusing to deliver a NO_TRADE signal")
    png = render_signal_card(signal, candles, timeframe=timeframe, market=market)
    risk_pct = abs(signal.entry-signal.stop_loss)/signal.entry*100
    profit_pct = abs(signal.take_profit-signal.entry)/signal.entry*100
    caption = (f"{signal.direction} · {signal.symbol} · {timeframe}\n"
               f"SIGNAL · confidence {signal.evidence_score:.0f}% · R:R {signal.rr:.2f} · {market}\n"
               f"SL {signal.stop_loss:.8g} (-{risk_pct:.2f}%) · "
               f"ENTRY {signal.entry:.8g} · TP {signal.take_profit:.8g} (+{profit_pct:.2f}%)")
    await telegram.send_photo(png, caption, chat_id=chat_id)

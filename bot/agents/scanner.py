from .base import Agent


class ScannerAgent(Agent):
    name = "Сканер"
    role = "Выбирает все ликвидные USDT-пары рынка"

    async def pick(self, provider, cfg):
        tick = await provider.tickers()
        tick = [t for t in tick if t["qv"] >= cfg.min_quote_volume]
        tick.sort(key=lambda t: t["qv"], reverse=True)
        return tick[:cfg.top_n]

import asyncio
from .base import Agent
from ..models import Vote
from .. import strategy as S


class TimeMachineAgent(Agent):
    name = "Машина времени"
    role = "Бэктест стратегии на истории этой пары, до сигнала"
    weight = 1.2
    critical = True

    async def analyze(self, ctx):
        cfg = ctx.cfg
        trades = await asyncio.to_thread(S.backtest, ctx.bars[cfg.tf], cfg)
        side_tr = [t for t in trades if t[0] == ctx.side]
        use, label = (side_tr, "в эту сторону") if len(side_tr) >= cfg.bt_min_trades else (trades, "все")
        st = S.summarize(use)
        ctx.stats = {**st, "label": label}
        txt = f"{st['n']} сделок, винрейт {st['win']:.0f}%, ср. {st['avg_r']:+.2f}R, PF {st['pf']:.2f}"
        if st["n"] < cfg.bt_min_trades:
            return Vote(self.name, -0.5, veto=True, reason=f"мало истории ({st['n']} сделок)")
        if st["avg_r"] <= 0 or st["pf"] < cfg.bt_min_pf:
            return Vote(self.name, -1, veto=True, reason="история против: " + txt)
        return Vote(self.name, min(st["avg_r"] * 2, 1), reason=txt)

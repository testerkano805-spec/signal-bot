from .base import Agent
from ..models import Vote


class GoalAgent(Agent):
    name = "Цель и депозит"
    role = "Депозит, цель периода, дневной лимит убытка, макс. просадка, суммарный риск"
    weight = 0.4
    critical = True

    def __init__(self, account, store):
        self.account, self.store = account, store

    async def analyze(self, ctx):
        a, cfg = self.account, ctx.cfg
        a.roll()
        reason = a.halt_reason()
        if reason:
            return Vote(self.name, -1, veto=True, reason=reason)
        cap = cfg.max_open_risk / 100 * a.equity
        if self.store.open_risk() + a.equity * a.risk_pct() / 100 > cap:
            return Vote(self.name, -1, veto=True, reason=f"суммарный открытый риск > {cfg.max_open_risk:g}%")
        return Vote(self.name, 0.2, reason=f"прогресс цели {a.progress_pct():.0f}%, риск {a.risk_pct():.2f}%")

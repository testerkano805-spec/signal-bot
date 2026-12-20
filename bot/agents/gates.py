import time
import numpy as np
from .base import Agent
from ..models import Vote
from .. import indicators as I
from .. import strategy as S


class VolatilityAgent(Agent):
    name = "Волатильность"
    role = "Отсекает «мёртвый» и «бешеный» рынок по ATR"
    weight = 0.5
    critical = True

    async def analyze(self, ctx):
        b = ctx.bars[ctx.cfg.tf]
        cfg = ctx.cfg
        pct = I.atr(b.h, b.l, b.c)[-1] / ctx.price * 100
        if pct < cfg.vol_min:
            return Vote(self.name, -1, veto=True, reason=f"ATR {pct:.2f}% — рынок спит")
        if pct > cfg.vol_max:
            return Vote(self.name, -1, veto=True, reason=f"ATR {pct:.2f}% — слишком бурно")
        return Vote(self.name, 0.5 if 0.5 <= pct <= 3 else 0.0, reason=f"ATR {pct:.2f}%")


class BTCFilterAgent(Agent):
    name = "Фильтр BTC"
    role = "Не идём против BTC, если пара с ним коррелирует"
    weight = 0.6

    async def analyze(self, ctx):
        if ctx.symbol == "BTCUSDT" or not ctx.btc:
            return Vote(self.name, 0, reason="BTC — сам себе рынок")
        t = float(S.trend_series(ctx.btc[ctx.cfg.htf])[-1])
        a, b = ctx.bars[ctx.cfg.tf].c, ctx.btc[ctx.cfg.tf].c
        n = min(len(a), len(b), 101)
        ra, rb = np.diff(np.log(a[-n:])), np.diff(np.log(b[-n:]))
        corr = float(np.corrcoef(ra, rb)[0, 1]) if n > 20 else 0.0
        aligned = ctx.side * t
        if aligned < -0.6 and corr > 0.6:
            return Vote(self.name, -1, veto=True, reason=f"против BTC ({t:+.2f}), корр. {corr:.2f}")
        return Vote(self.name, aligned * max(corr, 0), reason=f"BTC {t:+.2f}, корр. {corr:.2f}")


class EntryAgent(Agent):
    name = "Точка входа"
    role = "Ищет лучшую цену: откат к EMA20 или ретест пробитого уровня; стоп за свинг"
    weight = 0.3
    critical = True

    async def analyze(self, ctx):
        cfg, b, sd, p = ctx.cfg, ctx.bars[ctx.cfg.tf], ctx.side, ctx.price
        a = float(I.atr(b.h, b.l, b.c)[-1])
        e20 = float(I.ema(b.c, 20)[-1])
        lvl = (I.roll_max_prev(b.h, 20) if sd == 1 else I.roll_min_prev(b.l, 20))[-1]
        cands = []
        if (p - e20) * sd > 0.8 * a:
            cands.append((e20, "откат к EMA20"))
        if np.isfinite(lvl) and 0.3 * a < (p - lvl) * sd < 1.5 * a:
            cands.append((float(lvl), "ретест пробитого уровня"))
        valid = [(e, k) for e, k in cands if 0.3 * a <= (p - e) * sd <= 1.2 * a]
        entry, kind, why = p, "market", "по рынку"
        if valid:
            entry, why = min(valid, key=lambda x: abs(p - x[0]))
            kind = "limit"
        swing = float(b.l[-10:].min()) if sd == 1 else float(b.h[-10:].max())
        stop = max(cfg.sl_atr * a, min(abs(entry - swing) + 0.25 * a, 2.5 * a))
        ctx.entry, ctx.stop, ctx.entry_kind = entry, stop, kind
        better = abs(p - entry) / a
        txt = why + (f" (лучше рынка на {better:.1f} ATR)" if kind == "limit" else "") + f", стоп {stop / a:.1f} ATR"
        return Vote(self.name, min(better, 1.0) * 0.5, reason=txt)


class RiskAgent(Agent):
    name = "Риск и лот"
    role = "Стоп по ATR, размер лота, плечо, R:R с комиссиями"
    weight = 0.8
    critical = True

    async def analyze(self, ctx):
        cfg, b = ctx.cfg, ctx.bars[ctx.cfg.tf]
        a = float(I.atr(b.h, b.l, b.c)[-1])
        p, sd = (ctx.entry or ctx.price), ctx.side
        stop = ctx.stop or cfg.sl_atr * a
        tp_d = stop * cfg.tp_atr / cfg.sl_atr
        fee = 2 * cfg.fee * p
        rr = (tp_d - fee) / (stop + fee)
        bal = ctx.account.equity if ctx.account else cfg.balance
        rp = ctx.account.risk_pct() if ctx.account else cfg.risk_pct
        target_risk = bal * rp / 100
        qty = target_risk / stop
        lev = qty * p / bal
        if lev > cfg.max_leverage:
            qty = bal * cfg.max_leverage / p
            lev = cfg.max_leverage
        risk = qty * stop
        ctx.plan = {"kind": ctx.entry_kind, "entry": p, "sl": p - sd * stop, "tp": p + sd * tp_d, "qty": qty,
                    "notional": qty * p, "risk_usd": risk, "leverage": lev, "rr": rr,
                    "stop_pct": stop / p * 100, "tp_pct": tp_d / p * 100}
        if rr < cfg.min_rr:
            return Vote(self.name, -1, veto=True, reason=f"R:R {rr:.2f} < {cfg.min_rr}")
        if risk < 0.3 * target_risk:
            return Vote(self.name, -1, veto=True, reason="плечо режет риск до <30% цели")
        return Vote(self.name, min(rr / 3, 1), reason=f"R:R {rr:.2f}, плечо {lev:.1f}x, риск ${risk:.2f}")


class ExposureAgent(Agent):
    name = "Портфель"
    role = "Лимиты: открытые сделки, кулдаун, дневной стоп"
    weight = 0.5
    critical = True

    def __init__(self, store):
        self.store = store

    async def analyze(self, ctx):
        cfg, st = ctx.cfg, self.store
        now = time.time()
        if now - st.last_ts(ctx.symbol) < cfg.cooldown_h * 3600:
            return Vote(self.name, -1, veto=True, reason="кулдаун по паре")
        if st.open_count() >= cfg.max_open:
            return Vote(self.name, -1, veto=True, reason=f"открыто {cfg.max_open} сигналов")
        if st.open_count(ctx.side) >= max(2, cfg.max_open - 1):
            return Vote(self.name, -1, veto=True, reason="перекос в одну сторону")
        if st.count_since(now - 86400, cfg.mode) >= cfg.daily_cap:
            return Vote(self.name, -1, veto=True, reason="дневной лимит сигналов")
        if st.closed_r_since(now - 86400) <= -3:
            return Vote(self.name, -1, veto=True, reason="дневной стоп -3R")
        return Vote(self.name, 0.3, reason=f"открыто {st.open_count()}/{cfg.max_open}")

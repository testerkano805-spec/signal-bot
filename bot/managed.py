"""Управляемый депозит: счёт, цель на день/месяц и «предохранители»."""
import json
import time
from datetime import datetime, timezone


class Account:
    def __init__(self, cfg, store):
        self.cfg, self.store = cfg, store
        raw = store.kv_get("account")
        if raw:
            self.s = json.loads(raw)
        else:
            d = cfg.deposit
            self.s = {"start": d, "equity": d, "peak": d, "goal_type": cfg.goal_type, "goal_pct": cfg.goal_pct,
                      "day": "", "day_start": d, "month": "", "month_start": d, "halted": False, "halt_reason": ""}
        self.roll()

    # ---------- состояние ----------
    def _save(self):
        self.store.kv_set("account", json.dumps(self.s))

    def roll(self, now=None):
        d = datetime.fromtimestamp(now or time.time(), timezone.utc)
        day, month = d.strftime("%Y-%m-%d"), d.strftime("%Y-%m")
        if self.s["day"] != day:
            self.s["day"], self.s["day_start"] = day, self.s["equity"]
        if self.s["month"] != month:
            self.s["month"], self.s["month_start"] = month, self.s["equity"]
        self._save()

    @property
    def equity(self):
        return self.s["equity"]

    def period_start(self):
        return self.s["day_start"] if self.s["goal_type"] == "day" else self.s["month_start"]

    def period_pnl(self):
        return self.equity - self.period_start()

    def target_usd(self):
        return self.period_start() * self.s["goal_pct"] / 100

    def progress_pct(self):
        t = self.target_usd()
        return self.period_pnl() / t * 100 if t > 0 else 0.0

    def drawdown_pct(self):
        return (self.s["peak"] - self.equity) / self.s["peak"] * 100

    def goal_label(self):
        per = "в день" if self.s["goal_type"] == "day" else "в месяц"
        return f"+{self.s['goal_pct']:g}% {per}"

    # ---------- предохранители ----------
    def halt_reason(self):
        if self.s["halted"]:
            return self.s["halt_reason"]
        day_pnl_pct = (self.equity - self.s["day_start"]) / self.s["day_start"] * 100
        if day_pnl_pct <= -self.cfg.daily_loss_limit:
            return f"дневной лимит убытка −{self.cfg.daily_loss_limit:g}% — стоп до завтра"
        if self.target_usd() > 0 and self.period_pnl() >= self.target_usd():
            return f"цель {self.goal_label()} достигнута — фиксирую, новых входов нет до нового периода"
        return ""

    def risk_pct(self):
        """Риск на сделку. Только снижается после просадки, но НИКОГДА не растёт «чтобы догнать цель»."""
        base = min(self.cfg.risk_pct, 1.0)
        dd = self.drawdown_pct()
        if dd >= 10:
            return base * 0.25
        if dd >= 5:
            return base * 0.5
        return base

    def apply(self, pnl_usd):
        self.roll()
        self.s["equity"] += pnl_usd
        self.s["peak"] = max(self.s["peak"], self.s["equity"])
        if self.drawdown_pct() >= self.cfg.max_dd:
            self.s["halted"] = True
            self.s["halt_reason"] = (f"просадка {self.drawdown_pct():.1f}% от пика ≥ {self.cfg.max_dd:g}% — "
                                     f"торговля остановлена, нужен ручной /resume_account")
        self._save()

    # ---------- команды ----------
    def set_deposit(self, x):
        for k in ("start", "equity", "peak", "day_start", "month_start"):
            self.s[k] = x
        self.s["halted"], self.s["halt_reason"] = False, ""
        self.roll()

    def set_goal(self, typ, pct):
        self.s["goal_type"], self.s["goal_pct"] = typ, pct
        self._save()

    def resume(self):
        self.s["halted"], self.s["halt_reason"] = False, ""
        self.s["peak"] = self.equity
        self._save()

    def feasibility(self):
        g, typ = self.s["goal_pct"], self.s["goal_type"]
        month = g if typ == "month" else ((1 + g / 100) ** 30 - 1) * 100
        rp = self.risk_pct()
        r_needed = g / rp
        if month <= 3:
            lvl = "умеренная"
        elif month <= 10:
            lvl = "агрессивная"
        else:
            lvl = "очень агрессивная: высокий шанс потерять заметную часть депозита"
        return (f"Цель {self.goal_label()} ≈ {month:.1f}% в месяц. Нужно ≈ {r_needed:.1f}R за период "
                f"при риске {rp:.2f}% на сделку. Оценка: {lvl} (моя эвристика, не гарантия).")

    def status_text(self):
        s = self.s
        reason = self.halt_reason()
        out = ["💼 <b>Управляемый депозит (бумажный режим)</b>",
               f"Стартовый: ${s['start']:,.2f} · сейчас: <b>${self.equity:,.2f}</b> ({(self.equity / s['start'] - 1) * 100:+.2f}%)",
               f"Цель: {self.goal_label()} · прогресс периода: {self.period_pnl():+.2f}$ из {self.target_usd():.2f}$ ({self.progress_pct():.0f}%)",
               f"Просадка от пика: {self.drawdown_pct():.1f}% (стоп при {self.cfg.max_dd:g}%) · риск на сделку {self.risk_pct():.2f}%",
               "⛔ " + reason if reason else "✅ Торговля разрешена",
               "", self.feasibility(),
               "<i>Цель — ориентир. Бот не повышает риск, чтобы её догнать, и не входит без хорошего сигнала.</i>"]
        return "\n".join(out)

"""Главный агент: запускает остальных, следит за их здоровьем, принимает решение, отчитывается."""
import asyncio
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .models import Ctx, Signal, Vote
from .agents.scanner import ScannerAgent
from .agents.analysts import TrendAgent, MomentumAgent, StructureAgent, VolumeAgent, MultiTimeframeAgent, CandleAgent
from .agents.gates import VolatilityAgent, BTCFilterAgent, RiskAgent, ExposureAgent, EntryAgent
from .config import TF_SECONDS
from .chart import render_chart
from urllib.parse import urlencode
from .agents.news import NewsAgent
from .agents.timemachine import TimeMachineAgent
from .agents.goal import GoalAgent
from .managed import Account

MAX_CONSEC_ERR = 5
PAUSE_SEC = 600


@dataclass
class Health:
    name: str
    role: str = ""
    runs: int = 0
    errors: int = 0
    consec: int = 0
    total_ms: float = 0.0
    last_ok: float = 0.0
    last_err: str = ""
    disabled_until: float = 0.0
    vetoes: int = 0


def fmt_dur(sec):
    m = sec / 60
    if m < 90:
        return f"{max(5, round(m / 5) * 5):.0f} мин"
    h = m / 60
    if h < 36:
        return (f"{h:.0f}" if h >= 10 else f"{h:.1f}".replace(".0", "")) + " ч"
    return f"{h / 24:.1f}".replace(".0", "") + " дн"


def fmt(p):
    if p >= 100:
        return f"{p:,.2f}".replace(",", " ")
    if p >= 1:
        return f"{p:.4f}"
    return f"{p:.6f}"


class Supervisor:
    def __init__(self, cfg, provider, store, tg, account=None, mode="swing"):
        self.cfg, self.provider, self.store, self.tg = cfg, provider, store, tg
        self.mode = mode
        self.consensus_semaphore = asyncio.Semaphore(2)
        self.scanner = ScannerAgent()
        self.analysts = [TrendAgent(), MomentumAgent(), StructureAgent(), CandleAgent(), VolumeAgent(), MultiTimeframeAgent()]
        self.account = account if account is not None else (Account(cfg, store) if cfg.managed else None)
        self.fast = ([GoalAgent(self.account, store)] if self.account else []) + \
            [ExposureAgent(store), VolatilityAgent(), BTCFilterAgent()]
        self.slow = [NewsAgent(cfg), TimeMachineAgent()]
        # порядок важен: сначала лимиты, потом точка входа, потом лот (он зависит от входа), потом тяжёлые проверки
        self.tiers = [self.fast, [EntryAgent()], [RiskAgent()], self.slow]
        self.paused = False
        self.cycle_no = 0
        self.last = {}                      # итоги последнего цикла
        self.alerts = []                    # аварийные сообщения для Telegram
        self._alerted = set()
        self.health = {}
        for a in [self.scanner, *self.analysts, *[g for t in self.tiers for g in t]]:
            self.health[a.name] = Health(a.name, a.role)
        self.health["Данные"] = Health("Данные", "Загрузка свечей с биржи")
        self.health["Трекер"] = Health("Трекер", "Следит, чем закончились выданные сигналы")
        self.by_name = {a.name: a for a in [*self.analysts, *[g for t in self.tiers for g in t]]}

    # ---------- надзор ----------
    async def run(self, name, coro):
        h = self.health[name]
        now = time.time()
        if h.disabled_until > now:
            coro.close()
            return None
        t0 = time.perf_counter()
        try:
            res = await asyncio.wait_for(coro, self.cfg.agent_timeout)
            h.runs += 1
            h.consec = 0
            h.last_ok = time.time()
            h.total_ms += (time.perf_counter() - t0) * 1000
            return res
        except asyncio.CancelledError:
            raise
        except Exception as e:
            h.runs += 1
            h.errors += 1
            h.consec += 1
            h.last_err = f"{type(e).__name__}: {e}"[:120]
            if h.consec >= MAX_CONSEC_ERR:
                h.disabled_until = time.time() + PAUSE_SEC
                h.consec = 0
                self.alerts.append(f"⛔ Агент «{name}» отключён на {PAUSE_SEC // 60} мин: {h.last_err}")
            return None

    async def vote(self, agent, ctx):
        v = await self.run(agent.name, agent.analyze(ctx))
        if v is None:
            return Vote(agent.name, skipped=True, reason="недоступен")
        if v.veto:
            self.health[agent.name].vetoes += 1
        return v

    # ---------- конвейер по одной паре ----------
    async def evaluate(self, item, btc):
        cfg = self.cfg
        sym = item["symbol"]
        bars = await self.run("Данные", self.provider.load(sym, [cfg.tf, cfg.htf], 1000))
        if not bars or len(bars[cfg.tf].c) < 300 or len(bars[cfg.htf].c) < 210:
            return None, "нет данных"
        ctx = Ctx(sym, bars, cfg, price=float(bars[cfg.tf].c[-1]), qv=item["qv"], btc=btc, account=self.account)

        # 1) аналитики: оценивают направление; единогласия НЕ требуется
        votes = await asyncio.gather(*[self.vote(a, ctx) for a in self.analysts])
        act = [(a, v) for a, v in zip(self.analysts, votes) if not v.skipped]
        if len(act) < 3:
            return None, "аналитики недоступны"
        tw = sum(a.weight for a, _ in act)
        score = sum(a.weight * v.score for a, v in act) / tw
        side = 1 if score > 0 else -1
        agree = sum(1 for _, v in act if v.score * side > 0.1)
        if abs(score) < cfg.entry_threshold:
            return None, "слабый консенсус"
        if agree < 3:
            return None, "мало согласных аналитиков"
        ctx.side = side

        # 2) быстрые стражи (дёшево), при вето сразу стоп
        gvotes = []
        for tier in self.tiers:
            res = await asyncio.gather(*[self.vote(g, ctx) for g in tier])
            gvotes += res
            for g, v in zip(tier, res):
                if v.skipped and g.critical:
                    return None, f"{g.name} недоступен"
                if v.veto:
                    return None, f"вето: {g.name}"

        gw = [(self.by_name[v.agent], v) for v in gvotes if not v.skipped]
        gate = sum(a.weight * v.score for a, v in gw) / sum(a.weight for a, _ in gw)
        conf = 100 * (0.6 * min(abs(score) / 0.8, 1) + 0.4 * (gate + 1) / 2)
        if conf < cfg.min_confidence:
            return None, "низкая уверенность"
        # Final data gate: only aligned live candles from three independent exchanges pass.
        try:
            from v2.trade_intelligence.providers.source_profiles import fetch_crypto_consensus
            async with self.consensus_semaphore:
                collection = await asyncio.wait_for(
                    asyncio.to_thread(fetch_crypto_consensus, sym, cfg.tf, 300, 0.15, 40),
                    timeout=50,
                )
            if collection.report.status != "CONFIRMED":
                for failure in collection.failures:
                    print(f"[{self.mode}] market source {failure.provider}: {failure.error}")
                return None, "расхождение или недостаток подтверждений котировок: " + collection.report.status
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            return None, f"источники котировок недоступны: {type(exc).__name__}"
        p = ctx.plan
        sig = Signal(sym, side, p["entry"], p["sl"], p["tp"], p["qty"], p["notional"], p["risk_usd"],
                     p["leverage"], p["rr"], conf, [(a.name, v) for a, v in act],
                     [(v.agent, v) for v in gvotes], ctx.stats, ctx.news, ts=time.time(), mode=self.mode,
                     kind=p["kind"], expires=time.time() + cfg.pending_bars * TF_SECONDS.get(cfg.tf, 3600),
                     now_price=ctx.price, chart=ctx.bars[cfg.tf], tf=cfg.tf,
                     check_ts=time.time() + (min(max(ctx.stats.get("hold_p80", cfg.max_hold), 2), cfg.max_hold)
                                            + (cfg.pending_bars if p["kind"] == "limit" else 0)) * TF_SECONDS.get(cfg.tf, 3600))
        return sig, "сигнал"

    # ---------- цикл ----------
    async def cycle(self):
        if not self.cfg.demo and not self.tg.dry and not self.tg.chat_id:
            print(f"[{self.mode}] жду /start от владельца в Telegram, цикл пропущен")
            return
        t0 = time.time()
        cfg = self.cfg
        self.cycle_no += 1
        items = await self.run("Сканер", self.scanner.pick(self.provider, cfg))
        if not items:
            self.last = {"no": self.cycle_no, "ts": time.time(), "pairs": 0, "reject": Counter(),
                         "sent": 0, "cands": 0, "sec": 0, "error": "сканер не вернул пары"}
            return
        btc = await self.run("Данные", self.provider.load("BTCUSDT", [cfg.tf, cfg.htf], 1000))
        res = await asyncio.gather(*[self.evaluate(it, btc) for it in items])
        rejects = Counter(r for s, r in res if s is None)
        sigs = sorted([s for s, _ in res if s is not None], key=lambda s: -s.conf)
        sent = 0
        for s in sigs:
            if sent >= cfg.max_per_cycle or self.store.open_count() >= cfg.max_open:
                break
            if self.store.count_since(time.time() - 86400, self.mode) >= cfg.daily_cap:
                break
            if self.account and self.store.open_risk() + s.risk_usd > cfg.max_open_risk / 100 * self.account.equity:
                break
            s.id = self.store.add_signal(s)
            await self.deliver(s)
            sent += 1
        self.last = {"no": self.cycle_no, "ts": time.time(), "pairs": len(items), "reject": rejects,
                     "sent": sent, "cands": len(sigs), "sec": time.time() - t0}
        print(f"[{self.mode} цикл {self.cycle_no}] пар {len(items)}, кандидатов {len(sigs)}, отправлено {sent}, "
              f"{time.time() - t0:.1f}с, отказы: {dict(rejects)}")

    # ---------- отчёты ----------
    def duration_text(self, s):
        st = s.stats
        if not st.get("hold_med"):
            return ""
        tf_s = TF_SECONDS.get(s.tf, 3600)
        return (f"⏱ Ожидаемая длительность: ≈ {fmt_dur(st['hold_med'] * tf_s)} "
                f"(80% таких сделок закрывались за {fmt_dur(st['hold_p80'] * tf_s)})")

    def caption(self, s):
        base = s.symbol[:-4]
        buy = s.side == 1
        head = ("⚡ <b>СКАЛЬПИНГ</b>" if s.mode == "scalp" else "📈 <b>СИГНАЛ</b>") + \
               f" · {'🟢 <b>BUY</b>' if buy else '🔴 <b>SELL</b>'} <b>{s.symbol}</b> · #{s.id}"
        sp = abs(s.entry - s.sl) / s.entry * 100
        tpp = abs(s.tp - s.entry) / s.entry * 100
        entry = (f"Вход: <code>{fmt(s.entry)}</code> (по рынку)" if s.kind == "market" else
                 f"Вход: <code>{fmt(s.entry)}</code> — <b>лимитный ордер</b> (сейчас {fmt(s.now_price)}), "
                 f"отмена, если не исполнится за {self.cfg.pending_bars} свечей")
        lines = [head, f"Уверенность {s.conf:.0f}%", "", entry,
                 f"🛑 Стоп-лосс: <code>{fmt(s.sl)}</code> (−{sp:.2f}%)",
                 f"🎯 Тейк-профит: <code>{fmt(s.tp)}</code> (+{tpp:.2f}%)",
                 f"R:R {s.rr:.2f} с комиссиями",
                 f"Лот: <b>{s.qty:.6g} {base}</b> (≈ ${s.notional:,.0f}, плечо {s.leverage:.1f}x) · риск <b>${s.risk_usd:.2f}</b>",
                 self.duration_text(s)]
        if s.check_ts:
            lines.append(f"🔔 Спрошу про результат через ≈ {fmt_dur(s.check_ts - s.ts)}")
        return "\n".join(x for x in lines if x is not None)

    def details(self, s):
        st = s.stats
        lines = [
            f"<b>#{s.id} {s.symbol}: детали анализа</b>",
            f"🕰 Машина времени ({st.get('label', '')}): {st['n']} сделок, винрейт {st['win']:.0f}%, "
            f"ср. {st['avg_r']:+.2f}R, PF {st['pf']:.2f}, макс. просадка {st['dd']:.1f}R",
            f"📰 {s.news or 'нет данных'}",
            *([f"💼 Депозит ${self.account.equity:,.2f} · цель {self.account.goal_label()}"] if self.account else []),
            "",
            "<b>Голоса:</b> " + " · ".join(f"{n} {v.score:+.2f}" for n, v in s.analyst_votes),
            "<b>Стражи:</b> " + " · ".join(f"{n}: {v.reason}" for n, v in s.gate_votes if not v.skipped),
        ]
        if self.cfg.journal_url:
            lines.append(f"📓 Дневник: {self.journal_link({'id': s.id, 'symbol': s.symbol, 'side': s.side, 'mode': s.mode, 'entry': s.entry, 'sl': s.sl, 'tp': s.tp})}")
        lines += ["", "<i>Это сигнал, а не приказ. Бот сам не торгует. Риск потери капитала — ваш.</i>"]
        return "\n".join(lines)

    def render(self, s):
        return self.caption(s) + "\n\n" + self.details(s)

    async def deliver(self, s):
        """Send the V2 dark PNG card through the existing Telegram photo transport."""
        try:
            from v2.trade_intelligence.models import Candle as V2Candle, Signal as V2Signal
            from v2.trade_intelligence.rendering import render_signal_card
            b = s.chart
            candles = [
                V2Candle(datetime.fromtimestamp(float(b.t[i]) / 1000, timezone.utc),
                         float(b.o[i]), float(b.h[i]), float(b.l[i]), float(b.c[i]), float(b.v[i]))
                for i in range(len(b.t))
            ]
            v2_signal = V2Signal(
                symbol=s.symbol, direction="BUY" if s.side == 1 else "SELL",
                evidence_score=float(s.conf), entry=float(s.entry),
                stop_loss=float(s.sl), take_profit=float(s.tp),
                timeframe=s.tf, rr=float(s.rr),
            )
            png = await asyncio.to_thread(render_signal_card, v2_signal, candles, s.tf)
            await self.tg.send_photo(png, self.caption(s))
            await self.tg.send(self.details(s))
        except Exception as e:
            print("V2 chart/photo error, falling back to legacy card:", e)
            try:
                png = await asyncio.to_thread(render_chart, s)
                await self.tg.send_photo(png, self.caption(s))
                await self.tg.send(self.details(s))
            except Exception as fallback_error:
                print("legacy chart/photo error:", fallback_error)
                await self.tg.send(self.render(s))

    def journal_link(self, row):
        g = (lambda k: row[k])
        params = {"id": g("id"), "symbol": g("symbol"), "side": "BUY" if g("side") == 1 else "SELL",
                  "mode": g("mode"), "entry": f"{g('entry'):.8g}", "sl": f"{g('sl'):.8g}", "tp": f"{g('tp'):.8g}"}
        return self.cfg.journal_url.rstrip("/") + "/#" + urlencode(params)

    async def ask_due(self):
        """Когда время сделки вышло, бот сам спрашивает: как результат?"""
        for row in self.store.due_checks(time.time(), self.mode):
            self.store.mark_asked(row["id"])
            st, r = row["status"], row["r"]
            auto = {"OPEN": "сделка ещё открыта", "PENDING": "лимитный вход ещё не исполнился",
                    "TP": f"закрыта по тейку ({(r or 0):+.2f}R)", "SL": f"закрыта по стопу ({(r or 0):+.2f}R)",
                    "EXPIRED": f"время вышло ({(r or 0):+.2f}R)"}.get(st, st)
            side = "BUY" if row["side"] == 1 else "SELL"
            text = (f"⏰ <b>#{row['id']} {row['symbol']} {side}</b>: ожидаемое время сделки прошло.\n"
                    f"По моему трекеру: {auto}.\n\nКак у тебя результат?")
            kb = [[{"text": "✅ В плюсе", "callback_data": f"r:{row['id']}:W"},
                   {"text": "❌ В минусе", "callback_data": f"r:{row['id']}:L"}],
                  [{"text": "⏭ Не входил", "callback_data": f"r:{row['id']}:S"}]]
            if self.cfg.journal_url:
                kb.append([{"text": "📓 Записать в дневник", "url": self.journal_link(row)}])
            await self.tg.send(text, markup={"inline_keyboard": kb})

    def status_text(self):
        L = self.last
        now = time.time()
        out = [f"🧠 <b>Главный агент — отчёт ({self.mode})</b>"]
        out.append("⏸ На паузе" if self.paused else "▶️ Работает")
        if L:
            when = datetime.fromtimestamp(L["ts"]).strftime("%H:%M:%S")
            out.append(f"Цикл #{L['no']} в {when}: пар {L['pairs']}, кандидатов {L['cands']}, "
                       f"отправлено {L['sent']}, {L['sec']:.0f} c")
            if L["reject"]:
                out.append("Отказы: " + ", ".join(f"{k} — {v}" for k, v in L["reject"].most_common(6)))
        else:
            out.append("Первый цикл ещё не завершён")
        out.append("")
        out.append("<b>Агенты:</b>")
        for h in self.health.values():
            if h.disabled_until > now:
                icon = f"⛔ отключён ещё {int(h.disabled_until - now)} с"
            elif h.runs and h.errors / h.runs > 0.3:
                icon = "⚠️ нестабилен"
            elif h.runs == 0:
                icon = "💤 ещё не запускался"
            else:
                icon = "✅"
            ms = h.total_ms / max(h.runs - h.errors, 1)
            extra = f", вето {h.vetoes}" if h.vetoes else ""
            err = f"\n    ↳ {h.last_err}" if h.last_err and h.errors else ""
            out.append(f"{icon} <b>{h.name}</b> — запусков {h.runs}, ошибок {h.errors}, {ms:.0f} мс{extra}{err}")
        return "\n".join(out)

    def agents_text(self):
        return "<b>Команда агентов:</b>\n" + "\n".join(f"• <b>{h.name}</b> — {h.role}" for h in self.health.values())

    def signals_text(self):
        rows = self.store.recent(10)
        if not rows:
            return "Сигналов пока не было."
        out = ["<b>Последние сигналы:</b>"]
        for r in rows:
            side = "LONG" if r["side"] == 1 else "SHORT"
            res = {"OPEN": "открыт", "PENDING": "ждёт входа", "CANCELLED": "отменён"}.get(r["status"]) or f"{r['status']} {r['r']:+.2f}R"
            out.append(f"#{r['id']} {side} {r['symbol']} @ {fmt(r['entry'])} · {r['conf']:.0f}% · {res}")
        return "\n".join(out)

    def stats_text(self):
        s = self.store.stats()
        if s["n"] == 0 and not self.store.user_stats():
            return f"Закрытых сигналов ещё нет. Открыто: {s['open']}."
        u = self.store.user_stats()
        mine = ""
        if u:
            w, l, sk = u.get("W", (0, 0)), u.get("L", (0, 0)), u.get("S", (0, 0))
            mine = f"\n🧾 Твои отчёты: плюс {w[0]}, минус {l[0]}, пропущено {sk[0]}, итог {w[1] + l[1]:+.2f}$"
        return (f"📊 Живая статистика бота: закрыто {s['n']}, винрейт {s['win']:.0f}%, "
                f"итог {s['sum_r']:+.2f}R, открыто {s['open']}" + mine)

    async def handle_command(self, text):
        parts = text.split()
        cmd, args = parts[0].split("@")[0].lower(), parts[1:]
        a = self.account
        if cmd in ("/account", "/deposit", "/goal", "/resume_account"):
            if not a:
                return "Управляемый депозит выключен (MANAGED=0)."
            try:
                if cmd == "/deposit" and args:
                    a.set_deposit(float(args[0]))
                    return "Депозит установлен, счёт сброшен.\n\n" + a.status_text()
                if cmd == "/goal" and len(args) == 2 and args[0] in ("day", "month"):
                    pct = float(args[1])
                    if not 0 < pct <= 100:
                        return "Процент цели должен быть от 0 до 100."
                    a.set_goal(args[0], pct)
                    return a.status_text()
                if cmd == "/resume_account":
                    a.resume()
                    return "Остановка снята, пик просадки сброшен.\n\n" + a.status_text()
            except ValueError:
                return "Не понял число. Пример: /deposit 1000 или /goal month 5"
            if cmd in ("/deposit", "/goal"):
                return "Формат: /deposit 1000 · /goal day 0.3 · /goal month 5"
            return a.status_text()
        return await self._cmd(cmd)

    async def _cmd(self, cmd):
        if cmd in ("/start", "/help"):
            return ("Я — бот-сигналист. Работает команда небольших агентов, главный агент следит за ними.\n"
                    "/status — кто как работает\n/agents — состав команды\n/signals — последние сигналы\n"
                    "/stats — живая статистика\n/journal — дневник сделок\n/scan — сканировать сейчас\n/pause /resume — пауза\n/account — депозит и цель\n/deposit 1000 · /goal month 5 · /goal day 0.3")
        if cmd == "/status":
            return self.status_text()
        if cmd == "/agents":
            return self.agents_text()
        if cmd == "/signals":
            return self.signals_text()
        if cmd == "/stats":
            return self.stats_text()
        if cmd == "/pause":
            self.paused = True
            return "⏸ Сканирование на паузе."
        if cmd == "/resume":
            self.paused = False
            return "▶️ Сканирование возобновлено."
        if cmd == "/scan":
            asyncio.create_task(self.cycle())
            return "🔎 Запускаю внеочередной цикл…"
        return None

    # ---------- фоновые циклы ----------
    async def scan_loop(self):
        while True:
            if not self.paused:
                try:
                    await self.cycle()
                except Exception as e:
                    print("cycle error:", e)
            await asyncio.sleep(self.cfg.scan_interval)

    async def outcome_loop(self):
        while True:
            await asyncio.sleep(120)
            try:
                await self.track_outcomes()
                await self.ask_due()
            except Exception as e:
                print("tracker error:", e)

    def resolve(self, row, b, now, tf_s):
        """Пошагово проверяет свечи: исполнился ли лимитный вход, что сработало первым — стоп или тейк."""
        sd, entry, sl, tp = row["side"], row["entry"], row["sl"], row["tp"]
        stop = abs(entry - sl)
        rr = abs(tp - entry) / stop
        ft = row["filled_ts"]            # открытие свечи, где вход исполнен (None = лимит ещё не исполнен)
        for j in range(len(b.t)):
            t = b.t[j] / 1000
            if t < row["ts"]:
                continue
            if ft is None:
                touched = b.l[j] <= entry if sd == 1 else b.h[j] >= entry
                away = b.h[j] >= tp if sd == 1 else b.l[j] <= tp
                if touched:
                    ft = t
                elif away or t >= row["expires"]:
                    return "CANCELLED", 0.0, None
                else:
                    continue
            if t < ft:
                continue
            hit_sl = b.l[j] <= sl if sd == 1 else b.h[j] >= sl
            hit_tp = b.h[j] >= tp if sd == 1 else b.l[j] <= tp
            if hit_sl:                    # консервативно: стоп проверяем первым
                return "SL", -1.0, ft
            if hit_tp and t > ft:         # тейк в той же свече, где исполнился вход, не засчитываем
                return "TP", rr, ft
        if ft is None:
            return ("CANCELLED", 0.0, None) if now >= row["expires"] else (None, 0.0, None)
        if now - row["ts"] > self.cfg.max_hold * tf_s:
            return "EXPIRED", sd * (b.c[-1] - entry) / stop, ft
        return None, 0.0, ft

    async def track_outcomes(self):
        if self.cfg.demo:
            return
        tf_s = TF_SECONDS.get(self.cfg.tf, 3600)
        for row in self.store.open_signals():
            if row["mode"] != self.mode:
                continue
            b = await self.run("Трекер", self.provider.klines(row["symbol"], self.cfg.tf, 300))
            if b is None:
                continue
            status, r, ft = self.resolve(row, b, time.time(), tf_s)
            tag = f"#{row['id']} {row['symbol']}"
            if status in ("SL", "TP", "EXPIRED"):
                stop = abs(row["entry"] - row["sl"])
                r -= 2 * self.cfg.fee * row["entry"] / stop          # комиссии
                self.store.close_signal(row["id"], status, r)
                icon = {"TP": "✅", "SL": "❌"}.get(status, "⌛")
                tail = ""
                if self.account:
                    self.account.apply(r * row["risk_usd"])
                    tail = f" · депозит ${self.account.equity:,.2f}"
                await self.tg.send(f"{icon} {tag}: {status}, {r:+.2f}R{tail}")
            elif status == "CANCELLED":
                self.store.close_signal(row["id"], "CANCELLED", None)
                await self.tg.send(f"⚪ {tag}: лимитный вход не исполнился, сигнал отменён")
            elif ft is not None and row["status"] == "PENDING":
                self.store.set_filled(row["id"], ft)
                await self.tg.send(f"📥 {tag}: лимитный вход исполнен")

    async def watchdog_loop(self):
        """Главный агент следит за остальными и пишет в Telegram, если кто-то сломался."""
        while True:
            await asyncio.sleep(60)
            now = time.time()
            for h in self.health.values():
                stale = (h.name in ("Сканер", "Данные") and h.last_ok and
                         now - h.last_ok > 3 * self.cfg.scan_interval)
                if stale and h.name not in self._alerted:
                    self._alerted.add(h.name)
                    self.alerts.append(f"⚠️ «{h.name}» не отвечает больше {int((now - h.last_ok) / 60)} мин")
                if not stale:
                    self._alerted.discard(h.name)
            while self.alerts:
                await self.tg.send(self.alerts.pop(0))

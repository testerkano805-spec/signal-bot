"""Хаб: несколько режимов (обычный + скальпинг) делят один депозит, одну базу и один Telegram."""
import asyncio
from .managed import Account
from .supervisor import Supervisor


class Hub:
    def __init__(self, base_cfg, cfgs, provider, store, tg):
        self.tg, self.store, self.cfg = tg, store, base_cfg
        self.account = Account(base_cfg, store) if base_cfg.managed else None
        self.sups = [Supervisor(c, provider, store, tg, account=self.account, mode=c.mode) for c in cfgs]

    def _link(self):
        return f"\n📓 Дневник: {self.cfg.journal_url}" if self.cfg.journal_url else ""

    async def on_callback(self, data):
        try:
            _, sid, res = data.split(":")
            sid = int(sid)
        except ValueError:
            return None
        row = self.store.get_signal(sid)
        if not row or res not in ("W", "L", "S"):
            return None
        self.store.set_user_result(sid, res)
        if res == "S":
            self.store.kv_set("pending_pnl", "")
            return f"Ок, #{sid} отмечен как «не входил»."
        self.store.kv_set("pending_pnl", sid)
        word = "в плюсе ✅" if res == "W" else "в минусе ❌"
        return (f"Записал: #{sid} {word}. Пришли сумму одним сообщением, например 15.5 "
                f"(знак не нужен, я учту его по кнопке), либо ничего не отправляй." + self._link())

    async def on_text(self, text):
        sid = self.store.kv_get("pending_pnl", "")
        if not sid:
            return None
        try:
            val = abs(float(text.replace(",", ".").replace("$", "").replace("+", "").replace("−", "-").strip()))
        except ValueError:
            return None
        row = self.store.get_signal(int(sid))
        pnl = val if row["user_result"] == "W" else -val
        self.store.set_user_pnl(int(sid), pnl)
        self.store.kv_set("pending_pnl", "")
        return f"Записал: #{sid} {pnl:+.2f}$. Итог по твоим отчётам: /stats" + self._link()

    async def handle_command(self, text):
        if not text.startswith("/"):
            return await self.on_text(text)
        cmd = text.split()[0].split("@")[0].lower()
        if cmd == "/status":
            return "\n\n".join(s.status_text() for s in self.sups)
        if cmd in ("/pause", "/resume"):
            for s in self.sups:
                s.paused = cmd == "/pause"
            return "⏸ Все режимы на паузе." if cmd == "/pause" else "▶️ Все режимы работают."
        if cmd == "/scan":
            for s in self.sups:
                asyncio.create_task(s.cycle())
            return "🔎 Запускаю внеочередной цикл во всех режимах…"
        if cmd == "/journal":
            return ("📓 Дневник сделок: " + self.cfg.journal_url) if self.cfg.journal_url else "Ссылка на дневник ещё не настроена (JOURNAL_URL)."
        if cmd == "/agents":
            modes = ", ".join(f"{s.mode} ({s.cfg.tf}/{s.cfg.htf}, топ-{s.cfg.top_n} пар)" for s in self.sups)
            return f"<b>Режимы:</b> {modes}\n\n" + self.sups[0].agents_text()
        return await self.sups[0].handle_command(text)

    async def once(self):
        for s in self.sups:
            await s.cycle()
            print(s.status_text().replace("<b>", "").replace("</b>", ""))

    async def run(self):
        tasks = []
        for s in self.sups:
            tasks += [s.scan_loop(), s.outcome_loop(), s.watchdog_loop()]
        await asyncio.gather(*tasks, self.tg.poll(self.handle_command, self.on_callback))

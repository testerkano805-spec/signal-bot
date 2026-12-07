"""Хаб: несколько режимов (обычный + скальпинг) делят один депозит, одну базу и один Telegram."""
import asyncio
from .managed import Account
from .supervisor import Supervisor


class Hub:
    def __init__(self, base_cfg, cfgs, provider, store, tg):
        self.tg, self.store = tg, store
        self.account = Account(base_cfg, store) if base_cfg.managed else None
        self.sups = [Supervisor(c, provider, store, tg, account=self.account, mode=c.mode) for c in cfgs]

    async def handle_command(self, text):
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
        await asyncio.gather(*tasks, self.tg.poll(self.handle_command))

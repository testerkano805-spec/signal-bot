"""Telegram navigation hub: visual glassmorphism screens with legacy command compatibility."""
import asyncio
from .managed import Account
from .supervisor import Supervisor
from .ui import render_card, section_card


class Hub:
    def __init__(self, base_cfg, cfgs, provider, store, tg):
        self.tg, self.store, self.cfg = tg, store, base_cfg
        self.account = Account(base_cfg, store) if base_cfg.managed else None
        self.sups = [Supervisor(c, provider, store, tg, account=self.account, mode=c.mode) for c in cfgs]

    def _photo(self, section="menu", caption="TRADE ECHO · DARK FINTECH"):
        return {"photo": render_card() if section == "menu" else section_card(section),
                "caption": caption, "markup": self._keyboard(section)}

    def _keyboard(self, section):
        back = [[{"text":"⬅️ Назад в меню","callback_data":"nav:menu"}]]
        menus = {
          "menu":[
            [{"text":"👤 Профиль","callback_data":"nav:profile"},{"text":"📡 Сигналы","callback_data":"nav:signals"}],
            [{"text":"💱 Калькулятор валют","callback_data":"nav:calculator"},{"text":"📊 Аналитика / Журнал","callback_data":"nav:analytics"}],
            [{"text":"💎 Тарифы / Прайс","callback_data":"nav:pricing"},{"text":"⚙️ Настройки","callback_data":"nav:settings"}],
            [{"text":"ℹ️ Помощь / Инфо","callback_data":"nav:help"}],
          ],
          "profile":[[{"text":"💳 Пополнить / Тарифы","callback_data":"nav:pricing"},{"text":"👥 Рефералы","callback_data":"action:referrals"}],*back],
          "signals":[[{"text":"🟢 Активные сигналы","callback_data":"action:active"},{"text":"🗂 История сигналов","callback_data":"action:history"}],[{"text":"📈 Статистика","callback_data":"action:stats"}],*back],
          "calculator":[[{"text":"💱 Выбрать валюту","callback_data":"action:currency"},{"text":"🔢 Ввести сумму","callback_data":"action:amount"}],[{"text":"⇄ Поменять местами","callback_data":"action:swap"}],*back],
          "analytics":[[{"text":"📅 За месяц","callback_data":"action:month"},{"text":"♾ За всё время","callback_data":"action:all"}],[{"text":"📤 Экспорт","callback_data":"action:export"}],*back],
          "pricing":[[{"text":"Выбрать тариф","callback_data":"action:choose_plan"},{"text":"Оплатить","callback_data":"action:pay"}],*back],
          "settings":[[{"text":"🔔 Уведомления: переключить","callback_data":"action:alerts"}],[{"text":"🌐 Язык: RU","callback_data":"action:language"},{"text":"🕒 Часовой пояс: UTC+5","callback_data":"action:timezone"}],*back],
          "help":[[{"text":"Статус системы","callback_data":"action:status"},{"text":"Команды","callback_data":"action:commands"}],*back],
        }
        return {"inline_keyboard":menus.get(section,menus["menu"])}

    def _screen(self, section):
        captions = {
          "menu":"TRADE ECHO · Главное меню",
          "profile":"Профиль · персональный статус",
          "signals":"Сигналы · контроль рынка",
          "calculator":"Калькулятор валют · источник курса не подключён",
          "analytics":"Аналитика · только сохранённые результаты",
          "pricing":"Тарифы · биллинг пока не подключён",
          "settings":"Настройки · Asia/Tashkent",
          "help":"Помощь · информация о функциях",
        }
        return self._photo(section, captions.get(section, "TRADE ECHO"))

    def _profile_text(self):
        user = self.tg.chat_id or "не определён"
        account = self.account.status_text() if self.account else "Управляемый бумажный счёт выключен."
        return f"<b>Профиль</b>\nTelegram ID: <code>{user}</code>\nРежим: paper trading\nПодписка: базовый доступ\n\n{account}"

    async def on_callback(self, data):
        if data.startswith("nav:"):
            section = data.split(":",1)[1]
            return self._screen(section)
        if data.startswith("r:"):
            try:
                _, sid, res = data.split(":"); sid=int(sid)
            except ValueError: return None
            row=self.store.get_signal(sid)
            if not row or res not in ("W","L","S"): return None
            self.store.set_user_result(sid,res)
            if res=="S":
                self.store.kv_set("pending_pnl","")
                return f"Ок, #{sid} отмечен как «не входил»."
            self.store.kv_set("pending_pnl",sid)
            return f"Записал #{sid}. Пришли сумму результата числом."
        actions = {
          "active":lambda: "\n".join(f"#{r['id']} {r['symbol']} · {r['status']}" for r in self.store.open_signals()) or "Активных сигналов нет.",
          "history":lambda: self.sups[0].signals_text(),
          "stats":lambda: self.sups[0].stats_text(),
          "month":lambda: self.sups[0].stats_text()+"\n\nПомесячный P/L появится после подтверждённой статистики.",
          "all":lambda: self.sups[0].stats_text(),
          "status":lambda: "\n\n".join(s.status_text() for s in self.sups),
          "commands":lambda: "/menu · /status · /signals · /stats · /scan · /pause · /resume · /journal",
          "referrals":lambda: "Реферальная система пока не подключена. Ссылки и начисления не имитируются.",
          "currency":lambda: "Выбор пары: USD/RUB (демо-пара). Реальный курс не подключён; конвертацию не рассчитываю без проверенного источника.",
          "amount":lambda: "Введите сумму и валютную пару после подключения источника курсов. Сейчас расчёт отключён, чтобы не показывать выдуманный курс.",
          "swap":lambda: "Пара USD/RUB ↔ RUB/USD переключена только в интерфейсе. Для расчёта нужен live FX provider.",
          "export":lambda: "Экспорт: используйте экспорт JSON в веб-журнале /journal. Серверный экспорт личных данных пока не подключён.",
          "choose_plan":lambda: "Доступен базовый режим. Платные тарифы не настроены и не продаются.",
          "pay":lambda: "Оплата отключена: платёжный провайдер и тарифы не подключены. Платёж не запрашивается.",
          "language":lambda: "Язык интерфейса: русский (RU). Другие языки пока не реализованы.",
          "timezone":lambda: "Часовой пояс: Asia/Tashkent (UTC+5).",
          "alerts":lambda: self._toggle_alerts(),
        }
        fn=actions.get(data.split(":",1)[1] if data.startswith("action:") else "")
        return fn() if fn else None

    def _toggle_alerts(self):
        current=self.store.kv_get("ui_alerts","1")=="1"
        self.store.kv_set("ui_alerts","0" if current else "1")
        return "Уведомления выключены." if current else "Уведомления включены."

    async def on_text(self, text):
        sid=self.store.kv_get("pending_pnl","")
        if not sid: return None
        try: val=abs(float(text.replace(",",".").replace("$","").strip()))
        except ValueError: return None
        row=self.store.get_signal(int(sid))
        pnl=val if row["user_result"]=="W" else -val
        self.store.set_user_pnl(int(sid),pnl); self.store.kv_set("pending_pnl","")
        return f"Записал: #{sid} {pnl:+.2f}$. Итог: /stats"

    async def handle_command(self, text):
        if not text.startswith("/"): return await self.on_text(text)
        cmd=text.split()[0].split("@")[0].lower()
        if cmd in ("/start","/menu"): return self._screen("menu")
        if cmd=="/help": return self._screen("help")
        if cmd=="/status": return "\n\n".join(s.status_text() for s in self.sups)
        if cmd in ("/pause","/resume"):
            for s in self.sups: s.paused=cmd=="/pause"
            return "⏸ Все режимы на паузе." if cmd=="/pause" else "▶️ Все режимы работают."
        if cmd=="/scan":
            for s in self.sups: asyncio.create_task(s.cycle())
            return "🔎 Запущен внеочередной цикл во всех режимах."
        if cmd=="/journal":
            return "📓 Журнал: "+(self.cfg.journal_url if self.cfg.journal_url else "JOURNAL_URL не настроен.")
        if cmd=="/agents":
            return self.sups[0].agents_text()
        if cmd=="/signals": return self.sups[0].signals_text()
        if cmd=="/stats": return self.sups[0].stats_text()
        if cmd=="/profile": return self._profile_text()
        return await self.sups[0].handle_command(text)

    async def once(self):
        for s in self.sups:
            await s.cycle()
            print(s.status_text().replace("<b>","").replace("</b>",""))

    async def run(self):
        tasks=[]
        for s in self.sups: tasks += [s.scan_loop(),s.outcome_loop(),s.watchdog_loop()]
        await asyncio.gather(*tasks,self.tg.poll(self.handle_command,self.on_callback))

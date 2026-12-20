"""Telegram application: visual-only navigation, section actions and small persistent input state."""
import asyncio
import aiohttp
from .managed import Account
from .supervisor import Supervisor
from .ui import render_card, section_card


class Hub:
    SECTIONS = {"menu","profile","signals","calculator","analytics","pricing","settings","help"}

    def __init__(self, base_cfg, cfgs, provider, store, tg):
        self.tg, self.store, self.cfg = tg, store, base_cfg
        self.account = Account(base_cfg, store) if base_cfg.managed else None
        self.sups = [Supervisor(c, provider, store, tg, account=self.account, mode=c.mode) for c in cfgs]

    def _photo(self, section="menu", caption="TRADE ECHO · DARK FINTECH"):
        png = render_card() if section == "menu" else section_card(section)
        return {"photo": png, "caption": caption, "markup": self._keyboard(section)}

    def _keyboard(self, section):
        back = [[{"text":"⬅️ Назад в меню","callback_data":"nav:menu"}]]
        menus = {
          "menu":[
            [{"text":"👤 Профиль","callback_data":"nav:profile"},{"text":"📡 Сигналы","callback_data":"nav:signals"}],
            [{"text":"💱 Калькулятор валют","callback_data":"nav:calculator"},{"text":"📊 Аналитика / Журнал","callback_data":"nav:analytics"}],
            [{"text":"💎 Тарифы / Прайс","callback_data":"nav:pricing"},{"text":"⚙️ Настройки","callback_data":"nav:settings"}],
            [{"text":"ℹ️ Помощь / Инфо","callback_data":"nav:help"}]],
          "profile":[[{"text":"💎 Тарифы","callback_data":"nav:pricing"},{"text":"👥 Рефералы","callback_data":"act:referrals"}],*back],
          "signals":[[{"text":"🟢 Активные","callback_data":"act:active"},{"text":"🗂 История","callback_data":"act:history"}],[{"text":"📈 Статистика","callback_data":"act:stats"}],*back],
          "calculator":[[{"text":"💱 Выбрать валюту","callback_data":"act:currency"},{"text":"🔢 Ввести сумму","callback_data":"act:amount"}],[{"text":"⇄ Поменять местами","callback_data":"act:swap"}],*back],
          "analytics":[[{"text":"📅 За месяц","callback_data":"act:month"},{"text":"♾ За всё время","callback_data":"act:all"}],[{"text":"📤 Экспорт","callback_data":"act:export"}],*back],
          "pricing":[[{"text":"Выбрать тариф","callback_data":"act:plans"},{"text":"Оплатить","callback_data":"act:pay"}],*back],
          "settings":[[{"text":"🔔 Уведомления","callback_data":"act:alerts"}],[{"text":"🌐 Язык","callback_data":"act:language"},{"text":"🕒 Часовой пояс","callback_data":"act:timezone"}],*back],
          "help":[[{"text":"Состояние системы","callback_data":"act:status"}],*back],
        }
        return {"inline_keyboard": menus.get(section, menus["menu"])}

    def _screen(self, section):
        captions = {
          "menu":"TRADE ECHO · Главное меню",
          "profile":"Профиль · бумажный режим и данные пользователя",
          "signals":"Сигналы · активные, история и статистика",
          "calculator":"Конвертер валют · котировка загружается из открытого FX API",
          "analytics":"Аналитика · данные сохранённых сделок",
          "pricing":"Тарифы · доступные условия",
          "settings":"Настройки · уведомления, язык и часовой пояс",
          "help":"Помощь · навигация по функциям",
        }
        return self._photo(section, captions.get(section, "TRADE ECHO"))

    async def _fx(self, amount=None):
        pair = self.store.kv_get("fx_pair", "USD/RUB")
        base, quote = pair.split("/")
        url = "https://api.frankfurter.app/latest"
        timeout = aiohttp.ClientTimeout(total=12)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, params={"from":base,"to":quote}) as response:
                response.raise_for_status()
                data = await response.json()
        rate = float(data["rates"][quote])
        self.store.kv_set("fx_rate", rate)
        self.store.kv_set("fx_date", data.get("date",""))
        if amount is None:
            return f"Курс {base}/{quote}: {rate:,.6f}\nДата курса: {data.get('date','не указана')}\nИсточник: Frankfurter API (референсные курсы, не биржевой execution quote)."
        return f"{amount:,.2f} {base} ≈ {amount*rate:,.2f} {quote}\nКурс: {rate:,.6f} · дата: {data.get('date','')}\nИсточник: Frankfurter API."

    async def on_callback(self, data):
        if data.startswith("nav:"):
            section=data.split(":",1)[1]
            return self._screen(section if section in self.SECTIONS else "menu")
        if data.startswith("r:"):
            try: _,sid,res=data.split(":"); sid=int(sid)
            except ValueError: return "Некорректный результат."
            row=self.store.get_signal(sid)
            if not row or res not in ("W","L","S"): return "Сигнал не найден."
            self.store.set_user_result(sid,res)
            if res=="S":
                self.store.kv_set("pending_pnl","")
                return f"Сделка #{sid}: входа не было."
            self.store.kv_set("pending_pnl",sid)
            return f"Сигнал #{sid}: отправьте фактический результат в USD числом."
        if data.startswith("fx:"):
            pair=data.split(":",1)[1]
            if pair not in ("USD/RUB","EUR/USD"): return "Эта валютная пара не поддерживается."
            self.store.kv_set("fx_pair",pair)
            self.store.kv_set("fx_select_pending","")
            try: return await self._fx()
            except Exception as exc: return f"Курс {pair} недоступен ({type(exc).__name__}); расчёт не выполнен."
        if not data.startswith("act:"): return None
        action=data.split(":",1)[1]
        if action=="currency":
            self.store.kv_set("fx_select_pending","1")
            return {"photo":section_card("calculator"),"caption":"Выберите валютную пару:","markup":{"inline_keyboard":[[{"text":"USD ⇄ RUB","callback_data":"fx:USD/RUB"},{"text":"EUR ⇄ USD","callback_data":"fx:EUR/USD"}],[{"text":"⬅️ Назад в меню","callback_data":"nav:menu"}]]}}
        if data.startswith("fx:"): return None
        if action=="amount":
            self.store.kv_set("input_state","fx_amount")
            return "Введите сумму в исходной валюте. Курс будет запрошен у Frankfurter API."
        if action=="swap":
            pair=self.store.kv_get("fx_pair","USD/RUB")
            a,b=pair.split("/")
            self.store.kv_set("fx_pair",f"{b}/{a}")
            try: return await self._fx()
            except Exception as exc: return f"Не удалось получить курс: {type(exc).__name__}. Расчёт не выполнен."
        if action=="active":
            rows=self.store.open_signals()
            return "\n".join(f"#{r['id']} · {r['symbol']} · {r['status']}" for r in rows) or "Активных сигналов нет."
        if action=="history": return self.sups[0].signals_text()
        if action=="stats": return self.sups[0].stats_text()
        if action in ("month","all"): return self.sups[0].stats_text()+"\n\nПоказаны доступные сохранённые данные; непроверенные результаты не добавляются."
        if action=="export":
            rows=self.store.recent(500)
            lines=["id,symbol,status,entry,sl,tp,user_result,user_pnl"]
            lines += [f"{r['id']},{r['symbol']},{r['status']},{r['entry']},{r['sl']},{r['tp']},{r['user_result'] or ''},{r['user_pnl'] or ''}" for r in rows]
            return "CSV-экспорт (последние 500 записей):\n<pre>"+"\n".join(lines)[:3500]+"</pre>"
        if action=="plans": return "Базовый режим доступен. Платные тарифы и платёжный шлюз не настроены; списание средств отключено."
        if action=="pay": return "Оплата недоступна: платёжный провайдер не подключён. Данные карты не запрашиваются."
        if action=="referrals": return "Реферальные начисления не включены: нет атрибуции и антифрод-проверок."
        if action=="alerts":
            enabled=self.store.kv_get("ui_alerts","1")=="1"
            self.store.kv_set("ui_alerts","0" if enabled else "1")
            return "Уведомления: "+("выключены" if enabled else "включены")+"."
        if action=="language": return "Текущий язык: русский."
        if action=="timezone": return "Часовой пояс: Asia/Tashkent (UTC+5)."
        if action=="status": return "\n\n".join(s.status_text() for s in self.sups)
        return "Действие не найдено."

    async def on_text(self, text):
        state=self.store.kv_get("input_state","")
        if state=="fx_amount":
            try: amount=float(text.replace(",",".").replace(" ",""))
            except ValueError: return "Введите положительное число."
            if amount<=0 or amount>1e12: return "Сумма должна быть больше нуля и не превышать 1 трлн."
            self.store.kv_set("input_state","")
            try: return await self._fx(amount)
            except Exception as exc: return f"Курс недоступен ({type(exc).__name__}); конвертация не выполнена."
        sid=self.store.kv_get("pending_pnl","")
        if sid:
            try: val=float(text.replace(",",".").replace("$","").strip())
            except ValueError: return "Отправьте числовой результат в USD."
            row=self.store.get_signal(int(sid))
            if not row: self.store.kv_set("pending_pnl",""); return "Сигнал не найден."
            pnl=abs(val) if row["user_result"]=="W" else -abs(val)
            self.store.set_user_pnl(int(sid),pnl); self.store.kv_set("pending_pnl","")
            return f"Фактический результат #{sid}: {pnl:+.2f} USD."
        return None

    async def handle_command(self, text):
        if text.startswith("/"):
            command=text.split()[0].split("@")[0].lower()
            if command in ("/start","/menu"): return self._screen("menu")
            return "Используйте визуальное меню: /menu."
        return await self.on_text(text)

    async def once(self):
        for s in self.sups: await s.cycle()

    async def run(self):
        tasks=[]
        for s in self.sups: tasks += [s.scan_loop(),s.outcome_loop(),s.watchdog_loop()]
        await asyncio.gather(*tasks,self.tg.poll(self.handle_command,self.on_callback))

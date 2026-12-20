import asyncio
import json
import os
import re
import time
import aiohttp


class Telegram:
    def __init__(self, cfg, store):
        self.cfg, self.store = cfg, store
        self.dry = not cfg.telegram_token
        self.base = f"https://api.telegram.org/bot{cfg.telegram_token}"
        self._s = None
        self.chat_id = cfg.chat_id or store.kv_get("chat_id", "")

    async def _session(self):
        if self._s is None or self._s.closed:
            self._s = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40))
        return self._s

    def _show(self, text, markup=None, extra=""):
        print("\n[TELEGRAM dry-run]" + extra + "\n" + re.sub(r"</?[a-z]+>", "", text))
        if markup:
            print("кнопки:", [b.get("text") for row in markup["inline_keyboard"] for b in row])
        print()

    async def get_me(self):
        if self.dry: return None
        s = await self._session()
        async with s.get(self.base + "/getMe") as r:
            data = await r.json()
        if not data.get("ok"):
            raise RuntimeError("Telegram getMe failed: " + str(data))
        return data["result"]

    async def set_menu_commands(self):
        """Expose only the supported entry points in Telegram's command menu."""
        if self.dry: return
        s = await self._session()
        body = {"commands":[{"command":"start","description":"Открыть главное меню"},{"command":"menu","description":"Открыть главное меню"}]}
        async with s.post(self.base + "/setMyCommands", json=body) as r:
            if r.status != 200:
                print("telegram setMyCommands error", r.status, await r.text())

    async def send(self, text, chat_id=None, markup=None):
        chat_id = chat_id or self.chat_id
        if self.dry or not chat_id:
            return self._show(text, markup)
        s = await self._session()
        chunks = [text[i:i + 3900] for i in range(0, len(text), 3900)]
        for n, chunk in enumerate(chunks):
            body = {"chat_id": chat_id, "text": chunk, "parse_mode": "HTML", "disable_web_page_preview": True}
            if markup and n == len(chunks) - 1:
                body["reply_markup"] = markup
            async with s.post(self.base + "/sendMessage", json=body) as r:
                if r.status != 200:
                    print("telegram error", r.status, await r.text())

    async def send_photo(self, png, caption, chat_id=None, markup=None):
        chat_id = chat_id or self.chat_id
        if self.dry or not chat_id:
            os.makedirs("data/charts", exist_ok=True)
            path = f"data/charts/chart_{int(time.time() * 1000)}.png"
            open(path, "wb").write(png)
            return self._show(caption, markup, extra=f" [картинка сохранена: {path}]")
        s = await self._session()
        form = aiohttp.FormData()
        form.add_field("chat_id", str(chat_id))
        form.add_field("caption", caption[:1024])
        form.add_field("parse_mode", "HTML")
        form.add_field("photo", png, filename="signal.png", content_type="image/png")
        if markup:
            form.add_field("reply_markup", json.dumps(markup))
        async with s.post(self.base + "/sendPhoto", data=form) as r:
            if r.status != 200:
                print("telegram photo error", r.status, await r.text())
                raise RuntimeError("sendPhoto failed")

    async def _answer(self, cb_id, text):
        s = await self._session()
        async with s.post(self.base + "/answerCallbackQuery", json={"callback_query_id": cb_id, "text": text}):
            pass

    async def poll(self, handler, on_callback=None):
        """Long polling: команды, обычные сообщения (число-результат) и нажатия кнопок."""
        if self.dry:
            return
        offset = 0
        while True:
            try:
                s = await self._session()
                async with s.get(self.base + "/getUpdates", params={"offset": offset, "timeout": 30}) as r:
                    data = await r.json()
                for u in data.get("result", []):
                    offset = u["update_id"] + 1
                    cq = u.get("callback_query")
                    if cq:
                        cid = str((cq.get("message") or {}).get("chat", {}).get("id", ""))
                        if cid == str(self.chat_id) and on_callback:
                            reply = await on_callback(cq.get("data", ""))
                            await self._answer(cq["id"], "Открываю раздел" if not reply else "Готово")
                            if reply:
                                if isinstance(reply, dict) and reply.get("photo"):
                                    await self.send_photo(reply["photo"], reply.get("caption", ""), cid, reply.get("markup"))
                                else:
                                    await self.send(reply, cid)
                        continue
                    m = u.get("message") or {}
                    txt = (m.get("text") or "").strip()
                    cid = str((m.get("chat") or {}).get("id", ""))
                    if not txt:
                        continue
                    if not self.chat_id and txt.startswith("/start"):
                        self.chat_id = cid
                        self.store.kv_set("chat_id", cid)
                    if cid != str(self.chat_id):
                        continue
                    reply = await handler(txt)
                    if reply:
                        if isinstance(reply, dict) and reply.get("photo"):
                            await self.send_photo(reply["photo"], reply.get("caption", ""), cid, reply.get("markup"))
                        else:
                            await self.send(reply, cid)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print("poll error:", e)
                await asyncio.sleep(5)

    async def close(self):
        if self._s and not self._s.closed:
            await self._s.close()

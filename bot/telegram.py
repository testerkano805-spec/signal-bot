import asyncio
import re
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

    async def send(self, text, chat_id=None):
        chat_id = chat_id or self.chat_id
        if self.dry or not chat_id:
            print("\n[TELEGRAM dry-run]\n" + re.sub(r"</?[a-z]+>", "", text) + "\n")
            return
        s = await self._session()
        for i in range(0, len(text), 3900):
            async with s.post(self.base + "/sendMessage", json={
                    "chat_id": chat_id, "text": text[i:i + 3900],
                    "parse_mode": "HTML", "disable_web_page_preview": True}) as r:
                if r.status != 200:
                    print("telegram error", r.status, await r.text())

    async def poll(self, handler):
        """Long polling: принимает команды и передаёт их главному агенту."""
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
                    m = u.get("message") or {}
                    txt = (m.get("text") or "").strip()
                    cid = str((m.get("chat") or {}).get("id", ""))
                    if not txt.startswith("/"):
                        continue
                    if not self.chat_id and txt.startswith("/start"):
                        self.chat_id = cid
                        self.store.kv_set("chat_id", cid)
                    if cid != str(self.chat_id):
                        continue
                    reply = await handler(txt)
                    if reply:
                        await self.send(reply, cid)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print("poll error:", e)
                await asyncio.sleep(5)

    async def close(self):
        if self._s and not self._s.closed:
            await self._s.close()

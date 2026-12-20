import argparse
import asyncio
import os
import aiohttp
from aiohttp import web
from bot.config import load_config, make_profiles
from bot.data import BinanceProvider, DemoProvider
from bot.storage import Store
from bot.telegram import Telegram
from bot.hub import Hub\nfrom bot.ui import render_card, generate_preview_assets, generate_preview_assets


async def start_web():
    """Render требует, чтобы веб-сервис слушал порт $PORT. Заодно это адрес для самопинга."""
    port = os.getenv("PORT")
    if not port:
        return None

    async def ok(_):
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/", ok)
    app.router.add_get("/health", ok)
    app.router.add_get("/journal", lambda request: web.FileResponse(
        os.path.join(os.path.dirname(__file__), "journal", "echo.html")
    ))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(port)).start()
    return runner


async def keepalive():
    """Бесплатный Render усыпляет сервис через 15 минут без входящих запросов: пингуем сами себя."""
    url = os.getenv("RENDER_EXTERNAL_URL")
    if not url:
        return
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
        while True:
            await asyncio.sleep(540)
            try:
                async with s.get(url.rstrip("/") + "/health"):
                    pass
            except Exception:
                pass


async def amain(args):
    generate_preview_assets()\n    cfg = load_config(demo=args.demo)
    modes = [m.strip() for m in (args.modes or os.getenv("MODES", "swing,scalp")).split(",") if m.strip()]
    provider = DemoProvider(cfg) if cfg.demo else BinanceProvider(cfg)
    store = Store(cfg.db_path if not cfg.demo else "data/demo.db")
    tg = Telegram(cfg, store)
    hub = Hub(cfg, make_profiles(cfg, modes), provider, store, tg)
    try:
        if args.once:
            await hub.once()
            return
        identity = await tg.get_me()\n        if identity:\n            print('Telegram bot connected: @' + identity.get('username', 'unknown'))\n        await tg.set_menu_commands()\n        await tg.send_photo(render_card(), "TRADE ECHO · Главное меню", markup=hub._keyboard("menu"))
        runner = await start_web()
        try:
            await asyncio.gather(hub.run(), keepalive())
        finally:
            if runner:
                await runner.cleanup()
    finally:
        await provider.close()
        await tg.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="офлайн-данные, без интернета и Telegram")
    ap.add_argument("--once", action="store_true", help="один цикл и выход")
    ap.add_argument("--modes", default="", help="swing,scalp (по умолчанию оба)")
    asyncio.run(amain(ap.parse_args()))

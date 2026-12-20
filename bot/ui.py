"""Dark glassmorphism Telegram preview cards. Generated locally; no external image dependency."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import math

W, H = 1200, 720
BG = (8, 10, 13)
GREEN = (0, 230, 118)
ORANGE = (230, 126, 34)
WHITE = (244, 246, 248)
MUTED = (165, 172, 180)

def _font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for path in paths:
        try: return ImageFont.truetype(path, size)
        except OSError: pass
    return ImageFont.load_default()

def render_card(section="menu", title="МЕНЮ", subtitle="TRADE ECHO  /  FINTECH CONTROL", metrics=None):
    im = Image.new("RGB", (W, H), BG)
    px = im.load()
    for y in range(H):
        for x in range(W):
            glow = max(0, 1 - math.sqrt(((x-930)/560)**2 + ((y-100)/460)**2))
            glow2 = max(0, 1 - math.sqrt(((x-150)/480)**2 + ((y-650)/400)**2))
            px[x,y] = (8+int(24*glow2), 10+int(14*glow), 13+int(9*glow))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((48,42,1152,678), radius=38, fill=(255,255,255,12), outline=(255,255,255,46), width=2)
    d.rounded_rectangle((76,70,1124,650), radius=30, fill=(14,17,20,180), outline=(255,255,255,25), width=1)
    d.text((112,104), "TRADE ECHO  /  DIGITAL ASSET TERMINAL", font=_font(19,True), fill=GREEN)
    d.text((108,178), title, font=_font(76,True), fill=WHITE)
    d.text((112,280), subtitle, font=_font(25), fill=MUTED)
    d.line((112,344,1088,344), fill=(255,255,255,38), width=2)
    items = metrics or [("SIGNALS","Live market intelligence"),("RISK","Strict entry filters"),("JOURNAL","Verified trade history")]
    x=112
    for i,(a,b) in enumerate(items[:3]):
        d.rounded_rectangle((x,390,x+290,560), radius=22, fill=(255,255,255,13), outline=(255,255,255,35), width=2)
        d.text((x+24,420), a, font=_font(22,True), fill=GREEN if i!=1 else ORANGE)
        d.text((x+24,470), b, font=_font(17), fill=WHITE)
        x+=322
    d.text((112,604), "LIVE DATA ONLY  ·  NO FABRICATED PERFORMANCE", font=_font(16,True), fill=(145,153,160))
    d.ellipse((1030,570,1084,624), outline=GREEN, width=3)
    d.line((1047,597,1068,597), fill=GREEN, width=3)
    d.line((1060,588,1069,597,1060,606), fill=GREEN, width=3)
    out=BytesIO(); im.save(out, format="PNG", optimize=True); return out.getvalue()

def section_card(section):
    data = {
      "profile":("ПРОФИЛЬ","ACCOUNT OVERVIEW  /  USER STATUS",[("ACCOUNT","Paper trading"),("BALANCE","From local ledger"),("ACCESS","Telegram user")]),
      "signals":("СИГНАЛЫ","TRADE ECHO  /  MARKET MONITOR",[("BUY / SELL","Evidence gated"),("CONSENSUS","3 source check"),("HISTORY","Stored signals")]),
      "calculator":("КАЛЬКУЛЯТОР","CURRENCY CONVERTER  /  LIVE RATE REQUIRED",[("FROM","USD"),("TO","RUB"),("RATE","Not connected")]),
      "analytics":("АНАЛИТИКА","TRADE JOURNAL  /  VERIFIED RECORDS",[("P/L","No verified data"),("WIN RATE","Not calculated"),("HISTORY","Local database")]),
      "pricing":("ТАРИФЫ","PLANS  /  BILLING NOT CONNECTED",[("FREE","Current access"),("PRO","Not configured"),("ELITE","Not configured")]),
      "settings":("НАСТРОЙКИ","PREFERENCES  /  ASIA-TASHKENT",[("ALERTS","Toggle available"),("LANGUAGE","RU"),("TIMEZONE","UTC+5")]),
      "help":("ПОМОЩЬ","COMMANDS  /  SYSTEM INFORMATION",[("STATUS","Health overview"),("SIGNALS","Latest records"),("JOURNAL","Trade history")]),
    }
    title, sub, metrics = data.get(section, data["help"])
    return render_card(section,title,sub,metrics)


def generate_preview_assets(directory="assets/previews"):
    """Render the menu and every section card as reusable PNG files."""
    from pathlib import Path
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)
    files = {"00-menu.png": render_card()}
    for name in ("profile", "signals", "calculator", "analytics", "pricing", "settings", "help"):
        files[f"{name}.png"] = section_card(name)
    for name, payload in files.items():
        (out / name).write_bytes(payload)
    return [str(out / name) for name in files]

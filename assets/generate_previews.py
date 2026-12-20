"""Generate the Telegram UI preview PNGs into assets/previews/."""
from pathlib import Path
from bot.ui import render_card, section_card

OUT = Path("assets/previews")
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "00-menu.png").write_bytes(render_card())
for name in ("profile", "signals", "calculator", "analytics", "pricing", "settings", "help"):
    (OUT / f"{name}.png").write_bytes(section_card(name))
print(f"Generated {len(list(OUT.glob('*.png')))} preview cards in {OUT}")

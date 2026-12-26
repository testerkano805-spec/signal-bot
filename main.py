"""Legacy entrypoint intentionally disabled in the EarnPilot branch.

The original trading-bot source is preserved in:
backup/signal-bot-before-earnpilot-2026-12-26

EarnPilot runs as a Cloudflare Worker from src/index.js.
See README.md for deployment and Telegram webhook setup.
"""

raise SystemExit(
    "This branch is EarnPilot, not the trading signal bot. "
    "Deploy src/index.js as a Cloudflare Worker; see README.md."
)

import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import aiohttp
from .base import Agent
from ..models import Vote

FEEDS = ["https://www.coindesk.com/arc/outboundfeeds/rss/",
         "https://cointelegraph.com/rss"]
FNG = "https://api.alternative.me/fng/?limit=1"
POS = ["approval", "approved", "partnership", "adopt", "upgrade", "surge", "rally", "record high",
       "bullish", "launch", "integration", "inflow", "breakout"]
NEG = ["hack", "exploit", "stolen", "lawsuit", "sues", "ban", "delist", "bankrupt", "crash", "plunge",
       "bearish", "outflow", "investigation", "fraud", "halt", "depeg", "liquidation"]
CRIT = ["hack", "exploit", "stolen", "delist", "bankrupt", "fraud", "halt", "depeg", "sues"]
NAMES = {"BTC": ["bitcoin", "btc"], "ETH": ["ethereum", "ether", "eth"], "SOL": ["solana", "sol"],
         "BNB": ["bnb", "binance coin"], "XRP": ["xrp", "ripple"], "DOGE": ["dogecoin", "doge"],
         "ADA": ["cardano", "ada"]}


def _has(text, words):
    return [w for w in words if re.search(r"\b" + re.escape(w), text)]


class NewsAgent(Agent):
    name = "Новости"
    role = "RSS-заголовки (12 ч) + индекс страха и жадности"
    weight = 0.6
    critical = True      # news feed unavailable => fail closed, do not issue a signal

    def __init__(self, cfg):
        self.cfg = cfg
        self._cache = (0.0, [], None)

    async def _load(self):
        ts, items, fng = self._cache
        if time.time() - ts < 600:
            return items, fng
        items, fng = [], None
        feeds_ok = 0
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as s:
            for url in FEEDS:
                try:
                    async with s.get(url, headers={"User-Agent": "Mozilla/5.0"}) as r:
                        root = ET.fromstring(await r.text())
                    feeds_ok += 1
                    for it in root.iter("item"):
                        title = (it.findtext("title") or "").lower()
                        try:
                            age = time.time() - parsedate_to_datetime(it.findtext("pubDate")).timestamp()
                        except Exception:
                            continue
                        if age < 12 * 3600:
                            items.append(title)
                except Exception:
                    continue
            try:
                async with s.get(FNG) as r:
                    fng = int((await r.json())["data"][0]["value"])
            except Exception:
                pass
        if feeds_ok == 0:
            raise RuntimeError("все новостные RSS-источники недоступны")
        self._cache = (time.time(), items, fng)
        return items, fng

    async def analyze(self, ctx):
        if self.cfg.demo:
            ctx.news = "демо-режим"
            return Vote(self.name, 0, reason="демо: новости отключены")
        items, fng = await self._load()
        base = ctx.symbol[:-4]
        names = NAMES.get(base, [base.lower()])
        coin = [t for t in items if _has(t, names)]
        score, crit = 0.0, []
        for t, w in [(t, 1.0) for t in coin] + [(t, 0.25) for t in items if t not in coin]:
            p, n = len(_has(t, POS)), len(_has(t, NEG))
            score += w * (p - n)
            if _has(t, CRIT):
                crit.append((w, t))
        sent = max(-1, min(1, score / 4))
        fg = ""
        if fng is not None:
            fg = f", F&G {fng}"
            if fng >= 80:
                sent -= 0.2
            elif fng <= 20:
                sent += 0.2
        ctx.news = f"{len(coin)} заголовков по {base}, тон {sent:+.2f}{fg}"
        if ctx.side == 1 and any(w >= 1.0 for w, _ in crit):
            return Vote(self.name, -1, veto=True, reason="критичная новость по монете")
        if ctx.side == 1 and len(crit) >= 3:
            return Vote(self.name, -1, veto=True, reason="много критичных новостей по рынку")
        return Vote(self.name, max(-1, min(1, sent * ctx.side)), reason=ctx.news)

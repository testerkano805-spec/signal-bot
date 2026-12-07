import asyncio
import time
import zlib
import aiohttp
import numpy as np
from .models import Bars

BAD_SUFFIX = ("UPUSDT", "DOWNUSDT", "BULLUSDT", "BEARUSDT")
STABLES = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "EUR", "EURI", "AEUR", "USDE", "XUSD", "BFUSD"}


def _bars(rows):
    a = np.array([[float(x) for x in r[:6]] for r in rows], dtype=float)
    return Bars(t=a[:, 0], o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5])


class BinanceProvider:
    """Публичные рыночные данные Binance: ключи не нужны."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.base = cfg.api_base.rstrip("/")
        self._s = None
        self._sem = asyncio.Semaphore(8)

    async def _session(self):
        if self._s is None or self._s.closed:
            self._s = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
        return self._s

    async def _get(self, path, **params):
        s = await self._session()
        async with self._sem:
            async with s.get(self.base + path, params=params) as r:
                r.raise_for_status()
                return await r.json()

    async def tickers(self):
        data = await self._get("/api/v3/ticker/24hr")
        out = []
        for t in data:
            sym = t["symbol"]
            if not sym.endswith("USDT") or sym.endswith(BAD_SUFFIX):
                continue
            if sym[:-4] in STABLES:
                continue
            out.append({"symbol": sym, "qv": float(t["quoteVolume"]), "price": float(t["lastPrice"])})
        return out

    async def klines(self, symbol, tf, limit=1000):
        rows = await self._get("/api/v3/klines", symbol=symbol, interval=tf, limit=limit)
        return _bars(rows[:-1])        # последняя свеча не закрыта: выбрасываем

    async def load(self, symbol, tfs, limit=1000):
        res = await asyncio.gather(*[self.klines(symbol, tf, limit) for tf in tfs])
        return dict(zip(tfs, res))

    async def close(self):
        if self._s and not self._s.closed:
            await self._s.close()


class DemoProvider:
    """Офлайн-данные для проверки конвейера без интернета."""
    SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "AVAXUSDT",
            "LINKUSDT", "DOTUSDT", "NEARUSDT", "ATOMUSDT", "LTCUSDT", "UNIUSDT", "APTUSDT", "ARBUSDT"]

    def __init__(self, cfg=None):
        self._cache = {}

    def _series(self, sym, n=4800):
        if sym in self._cache:
            return self._cache[sym]
        rng = np.random.default_rng(zlib.crc32(sym.encode()))
        mu = np.zeros(n)
        i = 0
        while i < n:
            L = int(rng.integers(80, 300))
            mu[i:i + L] = rng.choice([-0.0007, 0.0, 0.0008, 0.0012])
            i += L
        ret = mu + rng.normal(0, 0.006, n)
        close = 100 * np.exp(np.cumsum(ret))
        open_ = np.concatenate([[close[0]], close[:-1]])
        spread = np.abs(rng.normal(0, 0.003, n)) + 0.001
        high = np.maximum(open_, close) * (1 + spread)
        low = np.minimum(open_, close) * (1 - spread)
        vol = np.exp(rng.normal(10, 0.4, n)) * (1 + 40 * np.abs(ret))
        end = int(time.time() // 3600 * 3600 * 1000)
        t = end - (n - np.arange(n)) * 3600_000
        self._cache[sym] = (t.astype(float), open_, high, low, close, vol)
        return self._cache[sym]

    async def tickers(self):
        return [{"symbol": s, "qv": 5e7 + 1e6 * k, "price": float(self._series(s)[4][-1])}
                for k, s in enumerate(self.SYMS)]

    async def klines(self, symbol, tf, limit=1000):
        t, o, h, l, c, v = self._series(symbol)
        if tf in ("1h", "5m", "15m"):
            return Bars(t[-limit:], o[-limit:], h[-limit:], l[-limit:], c[-limit:], v[-limit:])
        k = 4
        m = len(t) // k * k
        sl = slice(len(t) - m, None)
        t4 = t[sl].reshape(-1, k)[:, 0]
        o4 = o[sl].reshape(-1, k)[:, 0]
        h4 = h[sl].reshape(-1, k).max(axis=1)
        l4 = l[sl].reshape(-1, k).min(axis=1)
        c4 = c[sl].reshape(-1, k)[:, -1]
        v4 = v[sl].reshape(-1, k).sum(axis=1)
        return Bars(t4[-limit:], o4[-limit:], h4[-limit:], l4[-limit:], c4[-limit:], v4[-limit:])

    async def load(self, symbol, tfs, limit=1000):
        return {tf: await self.klines(symbol, tf, limit) for tf in tfs}

    async def close(self):
        pass

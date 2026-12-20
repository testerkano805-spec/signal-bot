"""Concurrent BTC/USD collection from independent market-data providers."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import time
from .ccxt_provider import CcxtProvider
from .yahoo_provider import YahooFinanceProvider
from .consensus import MarketSeries, ConsensusReport, compare_sources

@dataclass(frozen=True)
class FetchFailure:
    provider: str
    error: str

@dataclass(frozen=True)
class CollectionResult:
    report: ConsensusReport
    failures: tuple[FetchFailure, ...]

def _fetch_one(adapter, provider_symbol: str, timeframe: str, limit: int,
               canonical_symbol: str | None = None):
    last_error = None
    for attempt in range(2):
        try:
            if isinstance(adapter, CcxtProvider):
                fetched = adapter.fetch(provider_symbol, timeframe=timeframe, limit=limit)
            else:
                fetched = adapter.fetch(provider_symbol, timeframe=timeframe)
            return replace(fetched, symbol=canonical_symbol) if canonical_symbol else fetched
        except Exception as exc:
            last_error = exc
            if attempt == 0:
                time.sleep(0.8)
    raise last_error

def fetch_btc_usd_consensus(timeframe: str = "1h", limit: int = 250,
                            tolerance_pct: float = 0.15,
                            timeout_seconds: int = 25) -> CollectionResult:
    """Fetch all three sources concurrently; failed providers never count as votes."""
    adapters = [
        (CcxtProvider("kraken"), "BTC/USD"),
        (CcxtProvider("coinbaseexchange"), "BTC/USD"),
        (YahooFinanceProvider(), "BTC-USD"),
    ]
    series: list[MarketSeries] = []
    failures: list[FetchFailure] = []
    try:
        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="market-feed") as pool:
            futures = {
                pool.submit(_fetch_one, adapter, symbol, timeframe, limit, "BTC/USD"):
                (adapter, getattr(adapter, "name", type(adapter).__name__))
                for adapter, symbol in adapters
            }
            for future in as_completed(futures, timeout=timeout_seconds):
                adapter, provider_name = futures[future]
                try:
                    series.append(future.result())
                except Exception as exc:
                    failures.append(FetchFailure(provider_name, f"{type(exc).__name__}: {exc}"))
    except TimeoutError:
        completed = {f for f in futures if f.done()}
        for future, (adapter, provider_name) in futures.items():
            if future not in completed:
                failures.append(FetchFailure(provider_name, f"Timeout after {timeout_seconds}s"))
    finally:
        for adapter, _ in adapters:
            close = getattr(adapter, "close", None)
            if close:
                try:
                    close()
                except Exception:
                    pass
    report = compare_sources(series, tolerance_pct=tolerance_pct,
                             now=datetime.now(timezone.utc), min_sources=3)
    return CollectionResult(report, tuple(failures))

def normalize_crypto_symbol(symbol: str) -> str:
    """Normalize common bot tickers to a CCXT unified symbol without changing quote currency."""
    raw = symbol.strip().upper().replace("-", "/")
    if "/" in raw:
        parts = raw.split("/")
        if len(parts) != 2 or not all(parts):
            raise ValueError(f"Invalid crypto symbol: {symbol}")
        return f"{parts[0]}/{parts[1]}"
    for quote in ("USDT", "USDC", "BUSD", "USD", "BTC", "ETH"):
        if raw.endswith(quote) and len(raw) > len(quote):
            return f"{raw[:-len(quote)]}/{quote}"
    raise ValueError(f"Cannot infer quote currency for symbol: {symbol}")

def fetch_crypto_consensus(symbol: str, timeframe: str = "1h", limit: int = 300,
                           tolerance_pct: float = 0.15,
                           timeout_seconds: int = 40) -> CollectionResult:
    """Require aligned, closed candles from Binance, Kraken, and Coinbase Exchange."""
    canonical = normalize_crypto_symbol(symbol)
    adapters = [
        (CcxtProvider("binance"), canonical),
        (CcxtProvider("kraken"), canonical),
        (CcxtProvider("coinbaseexchange"), canonical),
    ]
    series: list[MarketSeries] = []
    failures: list[FetchFailure] = []
    try:
        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="crypto-consensus") as pool:
            futures = {
                pool.submit(_fetch_one, adapter, provider_symbol, timeframe, limit):
                (adapter, getattr(adapter, "name", type(adapter).__name__))
                for adapter, provider_symbol in adapters
            }
            for future in as_completed(futures, timeout=timeout_seconds):
                _, provider_name = futures[future]
                try:
                    series.append(future.result())
                except Exception as exc:
                    failures.append(FetchFailure(provider_name, f"{type(exc).__name__}: {exc}"))
    except TimeoutError:
        completed = {future for future in futures if future.done()}
        for future, (_, provider_name) in futures.items():
            if future not in completed:
                failures.append(FetchFailure(provider_name, f"Timeout after {timeout_seconds}s"))
    finally:
        for adapter, _ in adapters:
            close = getattr(adapter, "close", None)
            if close:
                try:
                    close()
                except Exception:
                    pass
    report = compare_sources(series, tolerance_pct=tolerance_pct,
                             now=datetime.now(timezone.utc), min_sources=3)
    return CollectionResult(report, tuple(failures))

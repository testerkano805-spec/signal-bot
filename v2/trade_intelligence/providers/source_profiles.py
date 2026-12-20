"""Concurrent BTC/USD collection from independent market-data providers."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import datetime, timezone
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

def _fetch_one(adapter, provider_symbol: str, timeframe: str, limit: int):
    if isinstance(adapter, CcxtProvider):
        fetched = adapter.fetch(provider_symbol, timeframe=timeframe, limit=limit)
    else:
        fetched = adapter.fetch(provider_symbol, timeframe=timeframe)
    # Normalize provider-specific symbols to one canonical instrument.
    return replace(fetched, symbol="BTC/USD")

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
                pool.submit(_fetch_one, adapter, symbol, timeframe, limit):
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

"""Example independent-provider profile for BTC/USD.

The profile deliberately uses the same quote currency (USD) across sources.
It does not imply the endpoints are reachable until a live fetch is verified.
"""
from dataclasses import dataclass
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

def fetch_btc_usd_consensus(timeframe: str = "1h", limit: int = 250,
                            tolerance_pct: float = 0.15) -> CollectionResult:
    """Fetch BTC/USD from Kraken, Coinbase Exchange, and Yahoo Finance."""
    series: list[MarketSeries] = []
    failures: list[FetchFailure] = []
    adapters = [
        (CcxtProvider("kraken"), "BTC/USD"),
        (CcxtProvider("coinbaseexchange"), "BTC/USD"),
        (YahooFinanceProvider(), "BTC-USD"),
    ]
    for adapter, symbol in adapters:
        try:
            series.append(adapter.fetch(symbol, timeframe=timeframe, limit=limit)
                          if isinstance(adapter, CcxtProvider)
                          else adapter.fetch(symbol, timeframe=timeframe))
        except Exception as exc:
            failures.append(FetchFailure(getattr(adapter, "name", type(adapter).__name__),
                                         f"{type(exc).__name__}: {exc}"))
        finally:
            close = getattr(adapter, "close", None)
            if close:
                try:
                    close()
                except Exception:
                    pass
    report = compare_sources(series, tolerance_pct=tolerance_pct,
                             now=datetime.now(timezone.utc), min_sources=2)
    return CollectionResult(report, tuple(failures))

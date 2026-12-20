from datetime import datetime, timezone, timedelta
import unittest
from trade_intelligence.models import Candle
from trade_intelligence.providers.consensus import MarketSeries, compare_sources, validate_candles

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)

def series(provider, close, offset=0):
    rows = tuple(Candle(NOW-timedelta(hours=30-i), close+offset, close+offset+1,
                        close+offset-1, close+offset, 100) for i in range(30))
    return MarketSeries(provider, "BTC/USDT", "1h", rows, NOW)

class ConsensusTests(unittest.TestCase):
    def test_normalizes_common_crypto_symbols(self):
        from trade_intelligence.providers.source_profiles import normalize_crypto_symbol
        self.assertEqual(normalize_crypto_symbol("BTCUSDT"), "BTC/USDT")
        self.assertEqual(normalize_crypto_symbol("ETH/USD"), "ETH/USD")

    def test_consensus_within_tolerance(self):
        report=compare_sources([series("one",100),series("two",100.05),series("three",99.98)],
                               tolerance_pct=.15,now=NOW)
        self.assertEqual(report.status,"CONFIRMED")
    def test_detects_provider_disagreement(self):
        report=compare_sources([series("one",100),series("two",100),series("three",102)],
                               tolerance_pct=.15,now=NOW)
        self.assertEqual(report.status,"DISAGREEMENT")
    def test_rejects_stale_provider_and_needs_two(self):
        old=MarketSeries("old","BTC/USDT","1h",series("old",100).candles,NOW-timedelta(days=2))
        report=compare_sources([old,series("two",100)],now=NOW,min_sources=2)
        self.assertEqual(report.status,"INSUFFICIENT")
    def test_rejects_duplicate_timestamps(self):
        row=Candle(NOW,10,11,9,10,1)
        with self.assertRaises(ValueError):
            validate_candles([row]*30,now=NOW,timeframe="1h")
    def test_rejects_bad_ohlc(self):
        rows=list(series("one",100).candles)
        rows[-1]=Candle(rows[-1].timestamp,100,99,98,100,1)
        with self.assertRaises(ValueError):
            validate_candles(rows,now=NOW,timeframe="1h")
    def test_rejects_missing_alignment(self):
        a=series("one",100)
        b=MarketSeries("two",b"BTC/USDT".decode(),"1h",
                       tuple(Candle(c.timestamp+timedelta(minutes=1),c.open,c.high,c.low,c.close,c.volume) for c in a.candles),NOW)
        self.assertEqual(compare_sources([a,b],now=NOW).status,"INSUFFICIENT")

if __name__ == "__main__": unittest.main()

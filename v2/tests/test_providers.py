from datetime import datetime, timezone, timedelta
import unittest
from trade_intelligence.models import Candle
from trade_intelligence.providers import _validate_candles

class ProviderValidationTests(unittest.TestCase):
    def sample(self, i, high=11):
        return Candle(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(hours=i),10,high,9,10,1)
    def validate(self, candles):
        return _validate_candles(candles, now=datetime(2026,1,2,12,tzinfo=timezone.utc))
    def test_rejects_short_series(self):
        with self.assertRaises(ValueError):
            self.validate([])
    def test_rejects_duplicate_timestamps(self):
        with self.assertRaises(ValueError):
            self.validate([self.sample(0)]*30)
    def test_rejects_invalid_ohlc(self):
        candles=[self.sample(i,high=9) for i in range(30)]
        with self.assertRaises(ValueError):
            self.validate(candles)

if __name__ == "__main__": unittest.main()

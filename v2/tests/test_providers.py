from datetime import datetime, timezone, timedelta
import unittest
from trade_intelligence.models import Candle
from trade_intelligence.providers import _validate_candles

class ProviderValidationTests(unittest.TestCase):
    def sample(self, i, high=11):
        return Candle(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(minutes=i),10,high,9,10,1)
    def test_rejects_short_series(self):
        with self.assertRaises(ValueError):
            _validate_candles([])
    def test_rejects_duplicate_timestamps(self):
        with self.assertRaises(ValueError):
            _validate_candles([self.sample(0)]*30)
    def test_rejects_invalid_ohlc(self):
        candles=[self.sample(i,high=9) for i in range(30)]
        with self.assertRaises(ValueError):
            _validate_candles(candles)

if __name__ == "__main__": unittest.main()

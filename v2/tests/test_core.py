from datetime import datetime, timezone, timedelta
import unittest
from trade_intelligence.indicators import ema, rsi, atr
from trade_intelligence.models import Candle
from trade_intelligence.scenarios import time_machine
from trade_intelligence.strategies import STRATEGY_NAMES, evaluate
from trade_intelligence.clock import tashkent_time

class CoreTests(unittest.TestCase):
    def candles(self, n=260):
        out=[]
        price=100.0
        for i in range(n):
            old=price
            price *= 1.001 if i % 7 else .999
            out.append(Candle(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(hours=i),old,max(old,price)+.2,min(old,price)-.2,price,100+i))
        return out
    def test_ema_known(self):
        self.assertAlmostEqual(ema([1,2,3,4],2),3.5)
    def test_rsi_range(self):
        value=rsi([float(x) for x in range(20)])
        self.assertTrue(0 <= value <= 100)
    def test_atr_positive(self):
        self.assertGreater(atr(self.candles()),0)
    def test_35_strategies_declared(self):
        self.assertEqual(len(STRATEGY_NAMES),35)
        self.assertEqual(len(STRATEGY_NAMES),len(set(STRATEGY_NAMES)))
    def test_strategy_votes_bounded(self):
        votes=evaluate(self.candles())
        self.assertTrue(votes)
        self.assertTrue(all(0 <= x.strength <= 1 for x in votes))
    def test_time_machine_reproducible(self):
        closes=[100+i*.1+(i%3)*.03 for i in range(80)]
        a=time_machine(closes,simulations=200,seed=10)
        b=time_machine(closes,simulations=200,seed=10)
        self.assertEqual(a,b)
        self.assertAlmostEqual(a.up_fraction+a.down_fraction,1.0)
    def test_tashkent_conversion(self):
        x=tashkent_time(datetime(2026,1,1,tzinfo=timezone.utc))
        self.assertEqual(x.hour,5)

if __name__ == "__main__": unittest.main()

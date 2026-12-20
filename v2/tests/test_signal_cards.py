from datetime import datetime, timezone, timedelta
import unittest
from trade_intelligence.models import Candle, Signal
from trade_intelligence.pipeline import SignalGuards, evaluate_strict_signal
from trade_intelligence.rendering import render_signal_card

class SignalCardTests(unittest.TestCase):
    def candles(self):
        rows=[]; price=100.0
        for i in range(240):
            price += 0.12
            rows.append(Candle(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(hours=i),
                               price-.05,price+.2,price-.1,price,100))
        return rows

    def test_no_trade_when_consensus_missing(self):
        sig=evaluate_strict_signal("TESTUSDT","1h",self.candles(),
             SignalGuards(consensus_status="INSUFFICIENT",news_clear=True,
                          minimum_volatility_pct=0,maximum_volatility_pct=10))
        self.assertEqual(sig.direction,"NO_TRADE")
        self.assertTrue(any("consensus" in x.lower() for x in sig.blockers))

    def test_no_trade_when_news_status_unknown(self):
        sig=evaluate_strict_signal("TESTUSDT","1h",self.candles(),
             SignalGuards(consensus_status="CONFIRMED",news_clear=False,
                          minimum_volatility_pct=0,maximum_volatility_pct=10))
        self.assertEqual(sig.direction,"NO_TRADE")
        self.assertTrue(any("news" in x.lower() for x in sig.blockers))

    def test_empty_candles_fail_closed(self):
        sig=evaluate_strict_signal("TESTUSDT","1h",[],
             SignalGuards(consensus_status="CONFIRMED",news_clear=True))
        self.assertEqual(sig.direction,"NO_TRADE")
        self.assertIn("No candles supplied",sig.blockers)

    def test_card_rejects_no_trade(self):
        rows=self.candles()
        sig=Signal("TESTUSDT","NO_TRADE",50)
        with self.assertRaises(ValueError):
            render_signal_card(sig,rows)

    def test_card_returns_png(self):
        rows=self.candles()
        sig=Signal("TESTUSDT","BUY",82,entry=128.0,stop_loss=126.0,
                   take_profit=132.0,rr=2.0)
        png=render_signal_card(sig,rows,"1h")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

if __name__=="__main__": unittest.main()

from datetime import datetime, timezone, timedelta
import unittest
from trade_intelligence.models import Candle
from trade_intelligence.pipeline import SignalGuards, evaluate_strict_signal
from trade_intelligence.rendering import render_signal_card

class SignalCardTests(unittest.TestCase):
    def test_no_trade_when_consensus_missing(self):
        rows=[]
        price=100.0
        for i in range(240):
            price += 0.12
            rows.append(Candle(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(hours=i),
                               price-.05,price+.2,price-.1,price,100))
        sig=evaluate_strict_signal("TESTUSDT","1h",rows,
             SignalGuards(consensus_status="INSUFFICIENT",news_clear=True,
                          minimum_volatility_pct=0,maximum_volatility_pct=10))
        self.assertEqual(sig.direction,"NO_TRADE")
        self.assertTrue(any("consensus" in x.lower() for x in sig.blockers))

    def test_card_rejects_no_trade(self):
        from trade_intelligence.models import Signal
        rows=[Candle(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(hours=i),100,101,99,100,1) for i in range(30)]
        sig=Signal("TESTUSDT","NO_TRADE",50)
        with self.assertRaises(ValueError):
            render_signal_card(sig,rows)

if __name__=="__main__": unittest.main()

import json
import unittest
from unittest.mock import Mock
import pandas as pd
from streaming import LiveFeed, parse_kraken, parse_twelve_tick, observe_tick


class StreamingTest(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp("2026-12-17T22:31:05Z")
        self.start=self.now.floor("5min")

    def test_current_kraken_ohlc(self):
        row={"symbol":"BTC/USD","interval":5,"interval_begin":self.start.isoformat(),"open":10,"high":12,"low":9,"close":11}
        feed={"channel":"ohlc","type":"update","data":[row]}
        bar=parse_kraken(feed,self.now)[0]
        self.assertEqual(bar.close,11)
        self.assertFalse(bar.sampled)
        self.assertTrue(bar.current(self.now))
        self.assertFalse(bar.current(self.now+pd.Timedelta(seconds=16)))
        self.assertFalse(bar.current(self.start+pd.Timedelta(minutes=5)))
        for bad in (dict(row,high=8),dict(row,close=float("nan")),dict(row,interval_begin="invalid"),dict(row,interval_begin=(self.start-pd.Timedelta(minutes=5)).isoformat())):
            self.assertEqual(parse_kraken(dict(feed,data=[bad]),self.now),[])

    def test_twelve_ticks_and_no_old_or_future_data(self):
        tick={"event":"price","symbol":"EUR/USD","timestamp":int(self.now.timestamp()),"price":1.15}
        symbol,price,event=parse_twelve_tick(tick,self.now)
        bar=observe_tick(None,symbol,5,price,event,self.now)
        self.assertTrue(bar.sampled)
        n=event+pd.Timedelta(seconds=1)
        bar=observe_tick(bar,symbol,5,1.16,n,n)
        bar=observe_tick(bar,symbol,5,1.14,n,n)
        self.assertEqual((bar.open,bar.high,bar.low,bar.close),(1.15,1.16,1.14,1.14))
        self.assertIs(observe_tick(bar,symbol,5,9,event,self.now),bar)
        n=self.start+pd.Timedelta(minutes=5)
        following=observe_tick(bar,symbol,5,1.17,n,n)
        self.assertEqual(following.open,1.17)
        self.assertNotEqual(following.opening,bar.opening)
        self.assertIsNone(parse_twelve_tick(dict(tick,price=-1),self.now))
        self.assertIsNone(parse_twelve_tick(dict(tick,symbol="GBP/USD"),self.now))
        self.assertIsNone(parse_twelve_tick(dict(tick,timestamp=int(self.now.timestamp())-30),self.now))
        self.assertIsNone(parse_twelve_tick(dict(tick,timestamp=int(self.now.timestamp())+1),self.now))

    def test_subscribe_only_requested_and_plan_restrictions(self):
        ws=Mock()
        kr=LiveFeed("Kraken")
        kr._send_changes(ws,set(),{("BTC/USD",5),("ETH/USD",5)})
        req=json.loads(ws.send.call_args.args[0])
        self.assertEqual(req["params"]["symbol"],["BTC/USD","ETH/USD"])
        self.assertEqual(req["params"]["interval"],5)
        self.assertEqual(kr.read("INVALID",5),(None,"indisponível no plano de teste"))
        td=LiveFeed("Twelve Data","test-key")
        ws.reset_mock()
        td._send_changes(ws,set(),{("EUR/USD",5),("EUR/USD",1)})
        self.assertEqual(json.loads(ws.send.call_args.args[0])["params"]["symbols"],"EUR/USD")
        self.assertEqual(td.read("GBP/USD",5),(None,"indisponível no plano de teste"))
        self.assertIsNone(td.worker)

if __name__=="__main__":
    unittest.main()

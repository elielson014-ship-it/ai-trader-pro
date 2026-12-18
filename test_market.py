import unittest
import pandas as pd
from market import (closed_candles, freshness, indicators, assessment,
                    candles_from_kraken, candles_from_twelve, parse_forex_catalog, fetch_forex_catalog, CATALOG, market_snapshot, forming_candle, parse_twelve_quote)
from unittest.mock import patch
class MarketTest(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp("2026-12-17 22:30:00",tz="UTC")
        times=pd.date_range(end=self.now,periods=100,freq="5min")
        p=list(range(100,200))
        self.df=pd.DataFrame(dict(datetime=times,open=p,high=[i+1 for i in p],low=[i-1 for i in p],close=p))
    def test_closed_and_fresh(self):
        closed=closed_candles(self.df,5,self.now)
        self.assertEqual(len(closed),99)
        self.assertTrue(freshness(closed,5,self.now)[0])
        self.assertFalse(freshness(closed,5,self.now+pd.Timedelta(hours=1))[0])
    def test_forming_is_not_promoted_to_history(self):
        observed=self.now+pd.Timedelta(seconds=10)
        snap=market_snapshot(self.df,5,observed)
        self.assertEqual(len(snap["closed"]),99)
        self.assertEqual(len(snap["forming"]),1)
        self.assertEqual(forming_candle(snap["forming"],5,observed,observed).close.iloc[-1],199)
        self.assertIsNone(forming_candle(snap["forming"],5,observed,self.now+pd.Timedelta(minutes=5)))
        self.assertEqual(len(snap["closed"]),99)
    def test_twelve_quote_validation(self):
        observed=self.now+pd.Timedelta(minutes=2)
        payload={"timestamp":int(self.now.timestamp()),"last_quote_at":int((self.now+pd.Timedelta(minutes=1)).timestamp()),"open":"10","high":"12","low":"9","close":"11","is_market_open":True}
        self.assertEqual(parse_twelve_quote(payload,5,observed).close.iloc[-1],11)
        self.assertIsNone(parse_twelve_quote(dict(payload,is_market_open=False),5,observed))
        self.assertIsNone(parse_twelve_quote(dict(payload,low="99"),5,observed))
        self.assertIsNone(parse_twelve_quote(dict(payload,last_quote_at=int((self.now-pd.Timedelta(minutes=1)).timestamp())),5,observed))
        self.assertIsNone(parse_twelve_quote(payload,5,self.now+pd.Timedelta(minutes=5)))
    def test_increasing_and_flat(self):
        self.assertEqual(indicators(self.df)["RSI 14"].iloc[-1],100)
        self.assertEqual(assessment(indicators(self.df))[0],"VIÉS DE ALTA")
        flat=self.df.copy()
        for k in ["open","high","low","close"]: flat[k]=5
        self.assertEqual(assessment(indicators(flat))[0],"AGUARDAR")
    def test_adapters(self):
        td={"values":[{"datetime":"2026-12-17 22:20:00","open":"1","high":"2","low":"0.8","close":"1.2"}]}
        self.assertEqual(len(candles_from_twelve(td)),1)
        kr={"error":[],"result":{"XXBTZUSD":[[1760000000,"1","2","0.8","1.2","1","1",1]],"last":1760000000}}
        self.assertEqual(len(candles_from_kraken(kr)),1)
        with self.assertRaises(ValueError): candles_from_twelve({"status":"error","code":429})
    def test_forex_catalog_real_symbols_only(self):
        payload = {"data": [
            {"symbol": "USD/BRL", "currency_group": "Exotic", "currency_base": "US Dollar", "currency_quote": "Brazilian Real"},
            {"symbol": "EUR/USD", "currency_group": "Major"},
            {"symbol": "EUR/USD"},
            {"symbol": "USD/XYZ", "currency_group": "Exotic"},
            {"symbol": "bad symbol"}, None,
        ], "status": "ok"}
        parsed = parse_forex_catalog(payload)
        self.assertEqual([p["symbol"] for p in parsed], ["EUR/USD", "USD/BRL", "USD/XYZ"])
        self.assertEqual(parsed[1]["quote"], "Brazilian Real")
        self.assertEqual(parsed[0]["group"], "Major")
        self.assertNotIn("GBP/USD", [p["symbol"] for p in parsed])
        with patch("market.get_json", return_value=payload) as mock:
            self.assertEqual(fetch_forex_catalog("test"), parsed)
            mock.assert_called_once_with("https://api.twelvedata.com/forex_pairs", {"format": "JSON", "apikey": "test"})
        for invalid in ({}, {"status":"error"}, {"data":[]}, {"data":[{"symbol":"INVALID"}]}):
            with self.assertRaises(ValueError):
                parse_forex_catalog(invalid)
        self.assertGreater(len(CATALOG["Forex"]), 50)
        self.assertEqual(len(CATALOG["Forex"]),len(set(CATALOG["Forex"])))

if __name__=="__main__": unittest.main()

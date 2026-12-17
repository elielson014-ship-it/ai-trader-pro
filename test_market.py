import unittest
import pandas as pd
from market import (closed_candles, freshness, indicators, assessment,
                    candles_from_kraken, candles_from_twelve, parse_forex_catalog, fetch_forex_catalog, CATALOG)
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

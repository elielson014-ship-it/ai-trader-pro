import unittest
import pandas as pd
from market import (closed_candles, freshness, indicators, assessment,
                    candles_from_kraken, candles_from_twelve, parse_forex_catalog, fetch_forex_catalog, CATALOG, market_snapshot, forming_candle, parse_twelve_quote, confluence_votes, TRIGGER_BREAKOUT, TRIGGER_CROSS, TRIGGER_REJECTION, trigger_description, strong_confluence)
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
        self.assertEqual(assessment(indicators(self.df))[0],"AGUARDAR") # no fresh breakout/crossover
        flat=self.df.copy()
        for k in ["open","high","low","close"]: flat[k]=5
        self.assertEqual(assessment(indicators(flat))[0],"AGUARDAR")
    def setup_rule_candles(self):
        return pd.DataFrame(dict(open=[100.0]*40,close=[100.8]*40,
            high=[102.0]*39+[101.0],low=[98.0]*39+[99.9],
            **{"EMA 9":[98.0]*40,"EMA 21":[97.0]*40,
               "RSI 14":[60]*40,"MACD":[1.0]*40,"Sinal MACD":[0.0]*40}))
    def test_background_alignment_needs_trigger(self):
        d=self.setup_rule_candles()
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("AGUARDAR",4))
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(votes[TRIGGER_CROSS],0)
    def test_breakout_uses_close_not_wick_and_prior_levels(self):
        d=self.setup_rule_candles()
        d.loc[39,["high","close"]]=[103.4,102.0]
        self.assertEqual(assessment(d)[0],"AGUARDAR") # touch, not a break
        d.loc[39,"close"]=103.0
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",5))
        self.assertEqual(votes[TRIGGER_BREAKOUT],1)
        self.assertEqual(votes[TRIGGER_CROSS],0)
        self.assertEqual(trigger_description(votes,"CALL"),"Rompimento de resistência")
        # Future data cannot change earlier votes.
        future=pd.concat([d,d.tail(1).assign(high=200)],ignore_index=True)
        self.assertTrue(confluence_votes(future).iloc[:40].equals(confluence_votes(d)))
    def test_crossover_without_breakout_and_insufficient_checks(self):
        d=self.setup_rule_candles()
        d.loc[38,"EMA 9"]=96.0
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",5))
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(votes[TRIGGER_CROSS],1)
        d.loc[39,"RSI 14"]=50
        self.assertEqual(assessment(d)[:2],("VIÉS DE ALTA",4))
        self.assertEqual(trigger_description(votes,"CALL"),"Cruzamento de alta EMA 9/21")
        d.loc[39,"MACD"]=0.0
        self.assertEqual(assessment(d)[:2],("AGUARDAR",3))
    def test_bearish_breakout_and_cross(self):
        d=self.setup_rule_candles()
        d[["EMA 9","EMA 21","RSI 14","MACD","Sinal MACD"]]=[101.0,102.0,40,-1.0,0.0]
        d.loc[39,["close","low","high"]]=[97.0,96.8,100.2]
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("VIÉS DE BAIXA",-5))
        self.assertEqual(votes[TRIGGER_BREAKOUT],-1)
        d.loc[39,["close","low","high"]]=[99.2,99.0,100.1]
        d.loc[38,"EMA 9"]=103.0
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("VIÉS DE BAIXA",-5))
        self.assertEqual(votes[TRIGGER_CROSS],-1)
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
    def test_breakout_alone_and_strong_combination(self):
        d=self.setup_rule_candles()
        d.loc[39,["high","close","RSI 14","MACD"]]=[103.4,103.0,50,0.0]
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",3))
        self.assertFalse(strong_confluence(votes,"CALL"))
        d.loc[38,"EMA 9"]=96
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",4))
        self.assertTrue(strong_confluence(votes,"CALL"))
    def test_support_resistance_rejection_and_invalid_touch(self):
        d=self.setup_rule_candles()
        d.loc[39,["open","close","low","high","RSI 14","MACD"]]=[99.6,100.5,98.1,100.8,50,0.0]
        label,score,votes=assessment(d)
        self.assertEqual(label,"VIÉS DE ALTA")
        self.assertEqual(votes[TRIGGER_REJECTION],1)
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(trigger_description(votes,"CALL"),"Toque e rejeição do suporte")
        d.loc[39,["open","close","low","high"]]=[100.6,99.6,99.3,102.0]
        label,score,votes=assessment(d)
        self.assertEqual(label,"VIÉS DE BAIXA")
        self.assertEqual(votes[TRIGGER_REJECTION],-1)
        self.assertEqual(trigger_description(votes,"PUT"),"Toque e rejeição da resistência")
        # A touch without a substantial rejection wick does not qualify.
        d.loc[39,["open","close","low","high"]]=[101.9,100.1,99.3,102.0]
        self.assertEqual(assessment(d)[0],"AGUARDAR")
        # Rejecting both extremes in the same wide candle is ambiguous.
        d.loc[39,["open","close","low","high"]]=[100.6,99.6,98.0,102.0]
        self.assertEqual(assessment(d)[0],"AGUARDAR")
    def test_conflicting_triggers_are_blocked(self):
        d=self.setup_rule_candles()
        d.loc[39,["close","low","high"]]=[97.0,96.8,100.1]
        d.loc[38,"EMA 9"]=96.0
        label,score,votes=assessment(d)
        self.assertEqual((label,score),("AGUARDAR",0))
        self.assertEqual(votes[TRIGGER_BREAKOUT],-1)
        self.assertEqual(votes[TRIGGER_CROSS],1)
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


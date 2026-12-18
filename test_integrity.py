import unittest
import pandas as pd
from market import candles_from_kraken,candles_from_twelve,normalize,indicators,historical_check

class IntegrityTest(unittest.TestCase):
    def test_malformed_provider_payloads(self):
        for payload in ([],None,{'result':None},{'result':{'X':[[123]]}}):
            with self.assertRaises(ValueError): candles_from_kraken(payload)
        for payload in ([],None,{'values':'bad'},{'values':[123]},{'values':[{'open':1}]}):
            with self.assertRaises(ValueError): candles_from_twelve(payload)
    def test_invalid_and_duplicate_columns(self):
        raw=pd.DataFrame({'open':[1],'close':[2],'high':[2],'low':[1],'datetime':['invalid']})
        with self.assertRaisesRegex(ValueError,'Horários'): normalize(raw)
        duplicate=pd.DataFrame([[1,1,2,2,1]],columns=['open',' Open ','close','high','low'])
        with self.assertRaisesRegex(ValueError,'duplicadas'): normalize(duplicate)
    def test_historical_check_level_trigger_and_cooldown(self):
        count=40
        d=pd.DataFrame({"datetime":pd.date_range("2026-01-01",periods=count,freq="5min",tz="UTC"),
            "open":list(range(100,140)),"close":[i+.5 for i in range(100,140)],
            "high":[i+.7 for i in range(100,140)],"low":[i-.1 for i in range(100,140)],
            "EMA 9":2,"EMA 21":1,"MACD":2,"Sinal MACD":1,"RSI 14":60})
        self.assertEqual(historical_check(d,5),(3,3))
        # A breakout is independently sufficient even with three votes.
        d["RSI 14"]=50
        d["MACD"]=d["Sinal MACD"]
        self.assertEqual(historical_check(d,5),(3,3))
        d["high"]+=10 # no breakout; no crossover either
        d["low"]-=10
        self.assertEqual(historical_check(d,5),(0,0))
    def test_historical_check_excludes_gaps(self):
        p=list(range(100,160))
        times=pd.date_range('2026-01-01',periods=len(p),freq='5min',tz='UTC')
        times=pd.Series(times);times.iloc[45:]+=pd.Timedelta(hours=1)
        raw=pd.DataFrame(dict(datetime=times,open=p,close=[x+.5 for x in p],high=[x+1 for x in p],low=p))
        d=indicators(raw)
        h,n=historical_check(d)
        h2,n2=historical_check(d,5)
        self.assertEqual(n2,n-1);self.assertEqual(h2,h-1)

if __name__=='__main__': unittest.main()


import unittest
import pandas as pd
from market import candles_from_kraken,candles_from_twelve,normalize,indicators,historical_check,assessment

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
    def test_historical_check_level_trigger_and_rearm(self):
        count=60
        prices=list(range(100,100+count))
        d=indicators(pd.DataFrame({"datetime":pd.date_range("2026-01-01",periods=count,freq="5min",tz="UTC"),
            "open":prices,"close":[i+.8 for i in prices],
            "high":[i+.85 for i in prices],"low":[i-.1 for i in prices]}))
        self.assertEqual(historical_check(d,5),(1,1))
        # A level trigger can still qualify with three confluences, because
        # trend and the completed directional candle are separately mandatory.
        d["RSI 14"]=50
        d["MACD"]=d["Sinal MACD"]
        self.assertEqual(historical_check(d,5),(1,1))
        # A closed doji loses the mandatory pattern while trend persists.
        d["open"]=d["open"].astype(float)
        d.loc[55,"open"]=d.loc[55,"close"]
        self.assertEqual(historical_check(d,5),(2,2))
        self.assertEqual(assessment(d,5,with_neutral=True)[-1],d.datetime.iloc[55])
        # A data gap immediately before the neutral candle is not evidence.
        gapped=d.copy()
        gapped.loc[55:,"datetime"]+=pd.Timedelta(hours=1)
        self.assertEqual(historical_check(gapped,5),(1,1))
        d["high"]+=10
        d["low"]-=10
        self.assertEqual(historical_check(d,5),(0,0))
    def test_historical_check_excludes_gaps(self):
        p=list(range(100,155))
        times=pd.date_range('2026-01-01',periods=len(p),freq='5min',tz='UTC')
        times=pd.Series(times);times.iloc[54:]+=pd.Timedelta(hours=1)
        raw=pd.DataFrame(dict(datetime=times,open=p,close=[x+.8 for x in p],high=[x+.85 for x in p],low=[x-.1 for x in p]))
        d=indicators(raw)
        h,n=historical_check(d)
        h2,n2=historical_check(d,5)
        self.assertEqual(n2,n-1);self.assertEqual(h2,h-1)

if __name__=='__main__': unittest.main()


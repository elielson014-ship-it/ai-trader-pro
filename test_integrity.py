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

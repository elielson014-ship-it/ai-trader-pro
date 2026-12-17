import unittest
import pandas as pd
from demo import (synthetic_candles,new_replay,visible,register_choice,advance,rate,monitor_observe,alert_wav)

class DemoTest(unittest.TestCase):
    def setUp(self):
        self.replay = new_replay(synthetic_candles('EUR/USD',5,42))
    def test_replay_no_future_and_win_loss_tie(self):
        r=self.replay
        for c in ['open','close','high','low']:
            r['data'].loc[50,c] = {'open':100,'close':101,'high':102,'low':99}[c]
            r['data'].loc[51,c] = {'open':100,'close':99,'high':101,'low':98}[c]
            r['data'].loc[52,c] = 100
        self.assertEqual(len(visible(r)),50)
        register_choice(r,'CALL',100)
        self.assertEqual(r['balance'],9900)
        with self.assertRaises(ValueError): register_choice(r,'CALL',100)
        advance(r)
        self.assertEqual(r['balance'],10080)
        self.assertEqual(len(visible(r)),51)
        register_choice(r,'CALL',100); advance(r)
        self.assertEqual(r['balance'],9980)
        register_choice(r,'PUT',100); advance(r)
        self.assertEqual(r['balance'],9980)
        self.assertEqual(rate(r['trades'],'Resultado'), (1,2))
        advance(r)
        self.assertEqual(len(r['observations']),4)
        self.assertEqual(len(r['trades']),3)
    def test_invalid_choice_and_last_candle(self):
        r=self.replay
        for invalid in [0,-1,True,999999,1.25]:
            with self.assertRaises(ValueError): register_choice(r,'CALL',invalid)
        r['cursor']=len(r['data'])
        with self.assertRaises(ValueError): register_choice(r,'PUT',100)
        advance(r)
    def test_monitor_exact_candle(self):
        hist={}
        now=pd.Timestamp('2026-12-17T20:05:03Z')
        first=pd.DataFrame({'datetime':[now.floor('5min')-pd.Timedelta(minutes=5)],'open':[100],'close':[101]})
        self.assertTrue(monitor_observe(hist,'Kraken','BTC/USD',5,first,4,now))
        self.assertFalse(monitor_observe(hist,'Kraken','BTC/USD',5,first,4,now))
        subsequent=pd.DataFrame({'datetime':[now.floor('5min')],'open':[101],'close':[102]})
        later=now+pd.Timedelta(minutes=5)
        monitor_observe(hist,'Kraken','BTC/USD',5,subsequent,0,later)
        self.assertEqual(rate(list(hist.values())),(1,1))
        self.assertFalse(monitor_observe({},'Kraken','BTC/USD',5,first,4,later))
    def test_monitor_missing_candle(self):
        hist={}
        now=pd.Timestamp('2026-12-17T20:05:03Z')
        first=pd.DataFrame({'datetime':[now.floor('5min')-pd.Timedelta(minutes=5)],'open':[100],'close':[101]})
        monitor_observe(hist,'Kraken','BTC/USD',5,first,4,now)
        jumped=pd.DataFrame({'datetime':[now.floor('5min')+pd.Timedelta(minutes=5)],'open':[101],'close':[102]})
        monitor_observe(hist,'Kraken','BTC/USD',5,jumped,0,now+pd.Timedelta(minutes=10))
        self.assertEqual(next(iter(hist.values()))['Avaliação'],'Sem vela correspondente')
        self.assertEqual(rate(list(hist.values())),(0,0))
    def test_tone(self):
        self.assertEqual(alert_wav()[:4],b'RIFF')

if __name__=='__main__': unittest.main()

import unittest
from unittest.mock import patch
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
    def test_replay_persistent_setup_does_not_repeat(self):
        r=self.replay
        with patch("demo.assessment",return_value=("VIÉS DE ALTA",4,{})):
            for _ in range(5): advance(r)
        self.assertEqual([ob["Leitura"] for ob in r["observations"]],
            ["CALL","AGUARDAR","AGUARDAR","AGUARDAR","AGUARDAR"])
    def test_replay_rearms_only_after_raw_neutral(self):
        r=self.replay
        states=[("VIÉS DE ALTA",4,{}),("VIÉS DE ALTA",4,{}),("VIÉS DE BAIXA",-4,{}),
                ("AGUARDAR",2,{}),("VIÉS DE BAIXA",-4,{}),("VIÉS DE BAIXA",-4,{})]
        with patch("demo.assessment",side_effect=states):
            for _ in states: advance(r)
        self.assertEqual([ob["Leitura"] for ob in r["observations"]],
            ["CALL","AGUARDAR","AGUARDAR","AGUARDAR","PUT","AGUARDAR"])
    def test_invalid_choice_and_last_candle(self):
        r=self.replay
        for invalid in [0,-1,True,999999,1.25]:
            with self.assertRaises(ValueError): register_choice(r,'CALL',invalid)
        r['cursor']=len(r['data'])
        with self.assertRaises(ValueError): register_choice(r,'PUT',100)
        advance(r)
    def test_qualified_level_signal_still_has_pause(self):
        history={}
        t=pd.Timestamp("2026-12-17T20:05:00Z")
        step=pd.Timedelta(minutes=5)
        d=pd.DataFrame({"datetime":[t-step],"open":[1.0],"close":[1.1]})
        self.assertTrue(monitor_observe(history,"Kraken","BTC/USD",5,d,1,t,qualified=True))
        self.assertEqual(history[("Kraken","BTC/USD",5,t)]["Regra"],"5.0")
        d["datetime"]=t
        self.assertFalse(monitor_observe(history,"Kraken","BTC/USD",5,d,-1,t+step,qualified=True))
        self.assertEqual(history[("Kraken","BTC/USD",5,t)]["Avaliação"],"Acerto")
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
    def test_monitor_rearm_and_exact_results(self):
        hist={}
        start=pd.Timestamp('2026-12-17T20:05:00Z')
        step=pd.Timedelta(minutes=5)
        def candle(t, opening, closing):
            return pd.DataFrame({'datetime':[t],'open':[opening],'close':[closing]})
        previous=candle(start-step,100,101)
        for score in (3,-3,0):
            self.assertFalse(monitor_observe(hist,'Kraken','BTC/USD',5,previous,score,start))
        self.assertTrue(monitor_observe(hist,'Kraken','BTC/USD',5,previous,4,start))
        self.assertFalse(monitor_observe(hist,'Kraken','BTC/USD',5,candle(start,101,102),-4,start+step))
        self.assertEqual(hist[('Kraken','BTC/USD',5,start)]['Avaliação'],'Acerto')
        # Another asset has its own lock.
        self.assertTrue(monitor_observe(hist,'Kraken','ETH/USD',5,candle(start,101,102),-4,start+step))
        # A direction change and several elapsed candles are not a reset.
        self.assertFalse(monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+step,102,103),-4,start+2*step))
        self.assertFalse(monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+2*step,103,104),0,start+3*step,
            neutral_closed=start+2*step))
        self.assertEqual(hist[('Kraken','BTC/USD',5,start)]['Rearme UTC'],start+2*step)
        self.assertTrue(monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+3*step,104,103),-4,start+4*step))
        # A forming candle may not settle an outcome or unlock the next reading.
        monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+4*step,103,104),0,start+4*step,
            neutral_closed=start+4*step)
        self.assertEqual(hist[('Kraken','BTC/USD',5,start+4*step)]['Avaliação'],'Pendente')
        self.assertNotIn('Rearme UTC',hist[('Kraken','BTC/USD',5,start+4*step)])
        self.assertFalse(monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+4*step,103,104),4,start+5*step))
        self.assertEqual(hist[('Kraken','BTC/USD',5,start+4*step)]['Avaliação'],'Erro')
        monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+5*step,104,103),0,start+6*step,
            neutral_closed=start+5*step)
        self.assertTrue(monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+6*step,103,104),4,start+7*step))
        monitor_observe(hist,'Kraken','BTC/USD',5,candle(start+7*step,104,104),0,start+8*step)
        self.assertEqual(hist[('Kraken','BTC/USD',5,start+7*step)]['Avaliação'],'Empate')
    def test_missing_or_unconfirmed_neutral_cannot_rearm(self):
        hist={}; start=pd.Timestamp("2026-12-17T20:05:00Z"); step=pd.Timedelta(minutes=5)
        def candle(t): return pd.DataFrame({"datetime":[t],"open":[1.0],"close":[1.1]})
        self.assertTrue(monitor_observe(hist,"Kraken","BTC/USD",5,candle(start-step),4,start))
        self.assertFalse(monitor_observe(hist,"Kraken","BTC/USD",5,candle(start+step),0,start+2*step,
            neutral_closed=start)) # missing bar from provider
        self.assertFalse(monitor_observe(hist,"Kraken","BTC/USD",5,candle(start+2*step),4,start+3*step))
        self.assertNotIn("Rearme UTC",hist[("Kraken","BTC/USD",5,start)])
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


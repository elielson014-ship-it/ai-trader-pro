import unittest
import pandas as pd
from alerting import alert_direction, target_timing
from demo import alert_wav

class AlertTest(unittest.TestCase):
    def setUp(self):
        self.start = pd.Timestamp('2026-12-17T20:00:00Z')
        self.target = self.start + pd.Timedelta(minutes=5)
        self.expiry = self.target + pd.Timedelta(minutes=5)
    def test_current_and_threshold(self):
        self.assertEqual(alert_direction(4,self.start,5,self.target),('CALL',self.expiry))
        self.assertEqual(alert_direction(-4,self.start,5,self.target),('PUT',self.expiry))
        for score in range(-3,4): self.assertEqual(alert_direction(score,self.start,5,self.target)[0],'AGUARDAR')
    def test_explicit_level_qualification(self):
        self.assertEqual(alert_direction(1,self.start,5,self.target,qualified=True),("CALL",self.expiry))
        self.assertEqual(alert_direction(-1,self.start,5,self.target,qualified=True),("PUT",self.expiry))
        self.assertEqual(alert_direction(5,self.start,5,self.target,qualified=False)[0],"AGUARDAR")
        self.assertEqual(alert_direction(1,self.start,5,self.expiry,qualified=True)[0],"AGUARDAR")
    def test_expired_future_and_queued(self):
        self.assertEqual(alert_direction(4,self.start,5,self.expiry),('AGUARDAR',None))
        self.assertEqual(alert_direction(-4,self.start,5,self.target-pd.Timedelta(seconds=1)),('AGUARDAR',None))
        self.assertEqual(alert_direction(4,self.start,5,self.target,queued=True),('AGUARDAR',None))
        self.assertEqual(alert_direction(4,None,5,self.target),('AGUARDAR',None))
    def test_candle_timing_and_late_alert(self):
        record=self.target+pd.Timedelta(seconds=7.5)
        info=target_timing(self.target,self.expiry,record,record)
        self.assertEqual(info['opening'],'17/12 17:05:00')
        self.assertEqual(info['closing'],'17/12 17:10:00')
        self.assertEqual(info['recorded'],'17/12 17:05:07')
        self.assertEqual(info['delay'],'7,5 s')
        self.assertIsNone(target_timing(self.target,self.expiry,record,self.expiry))
        self.assertIsNone(target_timing(self.target,self.expiry,self.target-pd.Timedelta(seconds=1),record))
    def test_candle_timing_midnight(self):
        target=pd.Timestamp('2026-12-18T02:55:00Z')
        expiry=target+pd.Timedelta(minutes=5)
        info=target_timing(target,expiry,target,target)
        self.assertEqual(info['opening'],'17/12 23:55:00')
        self.assertEqual(info['closing'],'18/12 00:00:00')
    def test_distinct_sounds(self):
        for direction in ('CALL','PUT','MIXED'): self.assertEqual(alert_wav(direction)[:4],b'RIFF')
        self.assertNotEqual(alert_wav('CALL'),alert_wav('PUT'))

if __name__=='__main__': unittest.main()


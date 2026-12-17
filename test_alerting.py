import unittest
import pandas as pd
from alerting import alert_direction
from demo import alert_wav

class AlertTest(unittest.TestCase):
    def setUp(self):
        self.start = pd.Timestamp('2026-12-17T20:00:00Z')
        self.target = self.start + pd.Timedelta(minutes=5)
        self.expiry = self.target + pd.Timedelta(minutes=5)
    def test_current_and_threshold(self):
        self.assertEqual(alert_direction(3,self.start,5,self.target),('CALL',self.expiry))
        self.assertEqual(alert_direction(-4,self.start,5,self.target),('PUT',self.expiry))
        for score in range(-2,3): self.assertEqual(alert_direction(score,self.start,5,self.target)[0],'AGUARDAR')
    def test_expired_future_and_queued(self):
        self.assertEqual(alert_direction(4,self.start,5,self.expiry),('AGUARDAR',None))
        self.assertEqual(alert_direction(-4,self.start,5,self.target-pd.Timedelta(seconds=1)),('AGUARDAR',None))
        self.assertEqual(alert_direction(4,self.start,5,self.target,queued=True),('AGUARDAR',None))
        self.assertEqual(alert_direction(4,None,5,self.target),('AGUARDAR',None))
    def test_distinct_sounds(self):
        for direction in ('CALL','PUT','MIXED'): self.assertEqual(alert_wav(direction)[:4],b'RIFF')
        self.assertNotEqual(alert_wav('CALL'),alert_wav('PUT'))

if __name__=='__main__': unittest.main()

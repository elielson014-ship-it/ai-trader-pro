"""Tests for the monitor's scheduling behavior without Streamlit or network."""
import ast
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, wait
import pandas as pd

class StableMonitorTest(unittest.TestCase):
    def setUp(self):
        self.tree=ast.parse(Path(__file__).with_name("app.py").read_text())
        self.now=pd.Timestamp("2026-12-17T22:30:00Z")
    def test_pause_disables_fragment_timer(self):
        f=next(n for n in ast.walk(self.tree) if isinstance(n,ast.FunctionDef) and n.name=="monitor")
        deco=f.decorator_list[0]
        expr=next(k.value for k in deco.keywords if k.arg=="run_every")
        code=compile(ast.Expression(expr),"app.py","eval")
        self.assertIsNone(eval(code,{"auto":False,"source":"Kraken","symbols":["BTC/USD"],"streaming_allowed":False}))
        self.assertEqual(eval(code,{"auto":True,"source":"Kraken","symbols":["BTC/USD"],"streaming_allowed":True}),4)
    def test_manual_public_request_collects_once_and_retains_on_error(self):
        calls=[]
        candle=pd.DataFrame({"datetime":[self.now-pd.Timedelta(minutes=5)],"open":[10],"high":[11],"low":[9],"close":[10]})
        raw={"closed":candle,"forming":None,"observed_at":self.now}
        def fetch(source,symbol,minutes):
            calls.append(symbol)
            return (raw,candle,None) if len(calls)==1 else (None,None,"Falha de rede")
        node=next(n for n in ast.walk(self.tree) if isinstance(n,ast.FunctionDef) and n.name=="refresh_public_snapshot")
        ns={"pd":pd,"wait":wait,"fetch_public_snapshot":fetch,"indicators":lambda d:d,
            "forming_candle":lambda *a:None}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"app.py","exec"),ns)
        refresh=ns["refresh_public_snapshot"]
        key=("Kraken",5,("BTC/USD",),"v45")
        cache={}
        with ThreadPoolExecutor(max_workers=1) as pool:
            snap=refresh(None,key,["BTC/USD"],"Kraken",5,self.now,False,False,"BTC/USD",cache,pool)
            self.assertEqual(calls,["BTC/USD"])
            self.assertIs(snap["fetched"][0][1],raw)
            self.assertIsNone(snap["fetched"][0][3])
            snap=refresh(snap,key,["BTC/USD"],"Kraken",5,self.now+pd.Timedelta(minutes=1),False,False,"BTC/USD",cache,pool)
            self.assertEqual(len(calls),1)
            snap=refresh(snap,key,["BTC/USD"],"Kraken",5,self.now+pd.Timedelta(minutes=1),False,True,"BTC/USD",cache,pool)
            self.assertEqual(len(calls),2)
            self.assertIs(snap["fetched"][0][1],raw)
            self.assertEqual(snap["fetched"][0][3],"Falha de rede")

if __name__=="__main__": unittest.main()

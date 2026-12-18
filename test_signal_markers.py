import ast
from pathlib import Path
import unittest
import pandas as pd
from alerting import MIN_CONFLUENCE, valid_record, CURRENT_RULE

# Exercise the actual chart marker helpers without requiring login or Streamlit.
tree=ast.parse(Path(__file__).with_name("app.py").read_text(encoding="utf-8"))
names={"timely_signal","registered_signal_markers"}
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
ns={"pd":pd,"ENTRY_WINDOW_SECONDS":10,"MIN_CONFLUENCE":MIN_CONFLUENCE,"valid_record":valid_record}
exec(compile(ast.Module(body=nodes,type_ignores=[]),"app.py","exec"),ns)
markers=ns["registered_signal_markers"]

class MarkerTest(unittest.TestCase):
    def test_confirmed_level_signal_and_strong_marker(self):
        t=pd.Timestamp("2026-12-17T20:05:00Z")
        history={("Kraken","BTC/USD",5,t):{"Leitura":"CALL","Confluência":2,
            "Regra":CURRENT_RULE,"Força":"Forte","Avaliação":"Acerto",
            "Aviso de abertura UTC":t,"Leitura observada UTC":t}}
        result=markers(history,"Kraken","BTC/USD",5,{int(t.timestamp())})
        self.assertEqual([x["text"] for x in result],["CALL · FORTE","✓ WIN"])
    def test_win_loss_pending_and_legacy(self):
        start=pd.Timestamp("2026-12-17T20:05:00Z")
        hist={}
        cases=[("CALL","Acerto",4,1),("PUT","Erro",-4,2),("PUT","Pendente",-4,1),
               ("CALL","Empate",4,1),("CALL","Acerto",3,1),("CALL","Acerto",4,20),
               ("CALL","Sem vela correspondente",4,1)]
        for i,(direction,result,score,delay) in enumerate(cases):
            t=start+pd.Timedelta(minutes=10*i)
            observed=t+pd.Timedelta(seconds=delay)
            hist[("Kraken","BTC/USD",5,t)]={"Leitura":direction,"Confluência":score,
                "Avaliação":result,"Leitura observada UTC":observed,
                "Aviso de abertura UTC":observed if delay<=10 else None}
        bars={int(k[3].timestamp()) for k in hist}
        result=markers(hist,"Kraken","BTC/USD",5,bars)
        outcomes=[m for m in result if "WIN" in m["text"] or "LOSS" in m["text"]]
        self.assertEqual([(m["text"],m["color"],m["time"]) for m in outcomes],
            [("✓ WIN","#00e69b",int(start.timestamp())),
             ("✕ LOSS","#ff5964",int((start+pd.Timedelta(minutes=10)).timestamp()))])
        self.assertEqual(len(result),8)
        self.assertEqual(markers(hist,"Kraken","ETH/USD",5,bars),[])
        self.assertEqual(markers(hist,"Kraken","BTC/USD",5,set()),[])

if __name__=="__main__": unittest.main()


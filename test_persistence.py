import unittest
from uuid import uuid4
import pandas as pd
from persistence import AccountStore, pack, unpack, merge_history, BUCKET
from demo import monitor_observe

class FakeStorage:
    def __init__(self):
        self.public=None
        self.files={}
        self.fail=False
        self.uploads=0
    def get_bucket(self,name):
        if self.public is None: raise RuntimeError("Bucket not found")
        return {"public":self.public}
    def create_bucket(self,name,options):
        self.public=options["public"]
    def from_(self,name):
        assert name==BUCKET
        return self
    def download(self,path):
        if self.fail: raise RuntimeError("network unavailable")
        if path not in self.files: raise RuntimeError("Object not found")
        return self.files[path]
    def upload(self,path,file,file_options):
        assert file_options["upsert"]=="true"
        self.files[path]=file
        self.uploads+=1

class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.t=pd.Timestamp("2026-12-17T21:05:00Z")
        self.key=("Kraken","BTC/USD",5,self.t)
        self.history={self.key:{
            "Fonte":"Kraken","Ativo":"BTC/USD","Minutos":5,"target":self.t,
            "Registro UTC":self.t,"Vela avaliada UTC":self.t,"Leitura":"CALL",
            "Confluência":5,"Direção observada":"—","Avaliação":"Pendente",
            "Aviso de abertura UTC":self.t,"Leitura observada UTC":self.t,
            "Gatilho":"Rompimento de resistência","Confluências possíveis":7,"Regra":"5.0","Força":"Forte","Tendência":"Alta","Padrão de candle":"Engolfo de alta",
            "_opening_bar":{"open":123.45,"datetime":self.t}}}
        self.prefs={"vera_navigation":"Monitor de mercado","monitor_period":"5 minutos",
            "selection_Kraken_Criptomoedas":["BTC/USD","ETH/USD"],"monitor_sound":False,
            "detail_Kraken_Criptomoedas":"ETH/USD","vera_portable_enabled":True}
    def test_round_trip_across_logins_and_isolation(self):
        storage=FakeStorage()
        user=uuid4()
        first=AccountStore(storage,user)
        self.assertEqual(first.load(),({},{}))
        self.assertFalse(storage.public)
        stored,history=first.save({**self.prefs,"password":"secret"},self.history)
        reopened=AccountStore(storage,user)
        self.assertEqual(reopened.load(),(stored,history))
        self.assertEqual(stored,self.prefs)
        self.assertNotIn("_opening_bar",history[self.key])
        self.assertEqual(history[self.key]["Aviso de abertura UTC"],self.t)
        self.assertEqual(history[self.key]["Força"],"Forte")
        self.assertEqual(history[self.key]["Padrão de candle"],"Engolfo de alta")
        self.assertEqual(history[self.key]["Tendência"],"Alta")
        self.assertEqual(AccountStore(storage,uuid4()).load(),({},{}))
        with self.assertRaises(ValueError): AccountStore(storage,"../someone")
    def test_pending_result_after_relogin_and_merge(self):
        st=FakeStorage(); user=uuid4()
        AccountStore(st,user).save(self.prefs,self.history)
        p,h=AccountStore(st,user).load()
        changed=set()
        candle=pd.DataFrame({"datetime":[self.t],"open":[1.0],"close":[1.1]})
        self.assertFalse(monitor_observe(h,"Kraken","BTC/USD",5,candle,0,
            self.t+pd.Timedelta(minutes=5),changed))
        self.assertEqual(changed,{self.key})
        self.assertEqual(h[self.key]["Avaliação"],"Acerto")
        AccountStore(st,user).save({},h)
        # A stale tab saving a pending record must not erase a resolved WIN.
        AccountStore(st,user).save({"monitor_sound":True},self.history)
        prefs,history=AccountStore(st,user).load()
        self.assertTrue(prefs["monitor_sound"])
        self.assertEqual(prefs["detail_Kraken_Criptomoedas"],"ETH/USD")
        self.assertEqual(history[self.key]["Avaliação"],"Acerto")
        self.assertEqual(history[self.key]["Aviso de abertura UTC"],self.t)
        self.assertEqual(len(history),1)
    def test_rearm_survives_login_and_stale_tab_cannot_erase_it(self):
        storage=FakeStorage(); uid=uuid4()
        step=pd.Timedelta(minutes=5)
        first=AccountStore(storage,uid)
        first.save(self.prefs,self.history)
        prefs,h=first.load()
        neutral=pd.DataFrame({"datetime":[self.t],"open":[1.0],"close":[1.1]})
        dirty=set()
        monitor_observe(h,"Kraken","BTC/USD",5,neutral,0,self.t+step,dirty,neutral_closed=self.t)
        self.assertEqual(dirty,{self.key})
        first.save({},h)
        AccountStore(storage,uid).save({},self.history) # stale tab
        _,restored=AccountStore(storage,uid).load()
        self.assertEqual(restored[self.key]["Rearme UTC"],self.t)
        next_bar=pd.DataFrame({"datetime":[self.t+step],"open":[1.1],"close":[1.2]})
        self.assertTrue(monitor_observe(restored,"Kraken","BTC/USD",5,next_bar,4,self.t+2*step))
        # It must lock again after the new signal.
        next_bar["datetime"]=self.t+2*step
        self.assertFalse(monitor_observe(restored,"Kraken","BTC/USD",5,next_bar,4,self.t+3*step))
    def test_failure_does_not_overwrite_and_public_bucket_rejected(self):
        storage=FakeStorage()
        store=AccountStore(storage,uuid4()); store.save(self.prefs,self.history)
        old=storage.files.copy(); storage.fail=True
        with self.assertRaises(RuntimeError): store.save({"monitor_sound":True},{})
        self.assertEqual(old,storage.files)
        storage.fail=False; storage.public=True
        with self.assertRaises(RuntimeError): AccountStore(storage,uuid4()).load()
    def test_archive_has_no_1500_record_pruning(self):
        history={}
        for i in range(1601):
            t=self.t+pd.Timedelta(minutes=5*i)
            history[("Kraken","BTC/USD",5,t)]={**self.history[self.key],
                "target":t,"Registro UTC":t,"Vela avaliada UTC":t,
                "Aviso de abertura UTC":t,"Leitura observada UTC":t}
        _,loaded=unpack(pack(self.prefs,history))
        self.assertEqual(len(loaded),1601)
        self.assertIn(self.key,loaded)
    def test_missing_result_can_be_reconciled(self):
        history=unpack(pack({},self.history))[1]
        history[self.key]["Avaliação"]="Sem vela correspondente"
        changed=set()
        candle=pd.DataFrame({"datetime":[self.t],"open":[1.0],"close":[.9]})
        monitor_observe(history,"Kraken","BTC/USD",5,candle,0,self.t+pd.Timedelta(minutes=10),changed)
        self.assertEqual(history[self.key]["Avaliação"],"Erro")
        self.assertEqual(changed,{self.key})

if __name__=="__main__": unittest.main()

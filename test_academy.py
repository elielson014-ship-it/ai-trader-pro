"""Membership and Academy regression tests; fake Supabase, no network or payments."""
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import pandas as pd
from streamlit.testing.v1 import AppTest
from memberships import KEY, access_status, grant, can_trial, plan_of

NOW=datetime(2026,12,18,tzinfo=timezone.utc)
ADMIN="admin@example.invalid"
CLIENT="client@example.invalid"
BLOCKED="blocked@example.invalid"
LEGACY="legacy@example.invalid"


class MembershipTests(unittest.TestCase):
    def test_trial_and_expiry(self):
        self.assertEqual(access_status("pending",{},NOW),"pending")
        t=grant({},"trial",NOW); m={KEY:t}
        self.assertEqual(plan_of(m)["expires_at"],NOW+timedelta(days=7))
        self.assertEqual(access_status("pending",m,NOW),"approved")
        self.assertEqual(access_status("pending",m,NOW+timedelta(days=7)),"expired")
        self.assertFalse(can_trial(m))
        with self.assertRaises(ValueError): grant(m,"trial",NOW)
        self.assertEqual(access_status("blocked",m,NOW),"blocked")
    def test_month_extends_remaining_access(self):
        m={KEY:grant({},"trial",NOW)}
        renewal={KEY:grant(m,"monthly",NOW+timedelta(days=1))}
        self.assertEqual(plan_of(renewal)["expires_at"],NOW+timedelta(days=37))
        self.assertEqual(access_status("approved",renewal,NOW+timedelta(days=37)),"expired")
        self.assertEqual(access_status("approved",{},NOW),"approved")
        self.assertEqual(access_status("approved",{KEY:{"kind":"monthly","expires_at":"bad"}},NOW),"pending")


class Backend:
    def __init__(self):
        self.rows={}
        for email,status in [(ADMIN,"approved"),(CLIENT,"pending"),(BLOCKED,"blocked"),(LEGACY,"approved")]:
            self.rows[email]={"id":str(uuid4()),"email":email,"status":status,"created_at":"2026-12-18","app_metadata":{}}
    def user(self,email):
        if email is None: return None
        row=self.rows[email]
        return SimpleNamespace(id=row["id"],email=email,email_confirmed_at="2026-12-18",app_metadata=dict(row["app_metadata"]))
    def email_for(self,uid): return next(e for e,r in self.rows.items() if r["id"]==uid)
    def client(self,url,key): return Client(self,key=="test-service")


class Auth:
    def __init__(self,backend,service):
        self.backend=backend; self.service=service; self.current=None; self.admin=self
    def get_user(self): return SimpleNamespace(user=self.backend.user(self.current))
    def sign_in_with_password(self,credentials):
        self.current=credentials["email"]
        if self.current not in self.backend.rows: raise ValueError("invalid")
    def sign_out(self): self.current=None
    def sign_up(self,credentials):
        email=credentials["email"]
        self.backend.rows[email]={"id":str(uuid4()),"email":email,"status":"pending","created_at":"2026-12-18","app_metadata":{}}
    def get_user_by_id(self,uid):
        assert self.service
        return SimpleNamespace(user=self.backend.user(self.backend.email_for(uid)))
    def update_user_by_id(self,uid,attrs):
        assert self.service
        self.backend.rows[self.backend.email_for(uid)]["app_metadata"].update(attrs["app_metadata"])
        return self.get_user_by_id(uid)


class Client:
    def __init__(self,backend,service):
        self.backend=backend; self.service=service; self.auth=Auth(backend,service)
    def table(self,name):
        assert name=="profiles"; return Query(self)


class Query:
    def __init__(self,client):
        self.client=client; self.match=None; self.one=False; self.patch=None
    def select(self,*args): return self
    def order(self,*args,**kwargs): return self
    def eq(self,col,value): self.match=(col,value); return self
    def single(self): self.one=True;return self
    def update(self,values):
        assert self.client.service; self.patch=values;return self
    def execute(self):
        rows=list(self.client.backend.rows.values())
        if not self.client.service:
            rows=[r for r in rows if r["email"]==self.client.auth.current]
        if self.match: rows=[r for r in rows if r[self.match[0]]==self.match[1]]
        if self.patch:
            for r in rows:r.update(self.patch)
        return SimpleNamespace(data=rows[0].copy() if self.one else [r.copy() for r in rows])


class AcademyTests(unittest.TestCase):
    def setUp(self):
        self.backend=Backend()
        self.patch=patch("supabase.create_client",side_effect=self.backend.client)
        self.patch.start();self.addCleanup(self.patch.stop)
    def app(self,email=None):
        a=AppTest.from_file(str(Path(__file__).parent/"app.py"),default_timeout=25)
        a.secrets.update({"SUPABASE_URL":"https://example.invalid","SUPABASE_ANON_KEY":"test-anon","SUPABASE_SERVICE_ROLE_KEY":"test-service",
                          "ADMIN_EMAIL":ADMIN,"KRAKEN_EXTERNAL_LICENSE":True,"TWELVE_DATA_EXTERNAL_LICENSE":True})
        a.run();self.clean(a)
        if email:
            a.text_input[0].set_value(email)
            a.text_input[1].set_value("fake-pass")
            next(b for b in a.button if b.label=="Entrar").click().run();self.clean(a)
        return a
    def clean(self,a): self.assertEqual([e.message for e in a.exception],[])
    def test_public_and_admin_grant_then_restrict_client(self):
        a=self.app()
        self.assertTrue(any("Demonstração de 7 dias" in x.value for x in a.markdown))
        pending=self.app(CLIENT)
        self.assertFalse(pending.radio)
        admin=self.app(ADMIN)
        self.assertIn("↗  Mercado ao vivo",admin.radio(key="vera_navigation").options)
        admin.radio(key="vera_navigation").set_value("Administração").run();self.clean(admin)
        uid=self.backend.rows[CLIENT]["id"]
        admin.selectbox(key="vera_admin_customer").set_value(uid).run();self.clean(admin)
        admin.button(key="vera_trial_"+uid).click().run();self.clean(admin)
        self.assertEqual(plan_of(self.backend.rows[CLIENT]["app_metadata"])["kind"],"trial")
        self.assertEqual(self.backend.rows[CLIENT]["status"],"pending")
        client=self.app(CLIENT)
        nav=client.radio(key="vera_navigation")
        self.assertEqual(list(nav.options),["⌂  Visão geral","◇  Laboratório de velas","▤  Histórico CSV","?  Metodologia"])
        nav.set_value("Laboratório de velas").run();self.clean(client)
        self.assertTrue(client.slider(key="vera_lab_step"))
        self.assertTrue(any(m.label=="Corpo" for m in client.metric))
        self.assertFalse(any("CALL" in str(x.value) or "PUT" in str(x.value) for x in client.markdown))
        admin.checkbox(key="vera_month_confirm_"+uid).set_value(True).run();self.clean(admin)
        admin.button(key="vera_month_"+uid).click().run();self.clean(admin)
        self.assertEqual(plan_of(self.backend.rows[CLIENT]["app_metadata"])["kind"],"monthly")
        admin.button(key="vera_block_"+uid).click().run();self.clean(admin)
        blocked=self.app(CLIENT)
        self.assertTrue(any("bloqueado" in e.value.lower() for e in blocked.error))
        self.assertFalse(blocked.radio)
    def test_admin_payment_preparation_only(self):
        admin=self.app(ADMIN)
        admin.radio(key="vera_navigation").set_value("Administração").run();self.clean(admin)
        self.assertIn("Pagamentos",[t.label for t in admin.tabs])
        self.assertTrue(admin.text_input(key="vera_payment_link").disabled)
        self.assertTrue(any(m.label=="Após taxas estimadas" and m.value=="R$ 296,00" for m in admin.metric))
        admin.checkbox(key="vera_payment_ready").set_value(True).run(); self.clean(admin)
        admin.text_input(key="vera_payment_link").set_value("https://evil.example/abc").run(); self.clean(admin)
        self.assertTrue(any("link curto oficial" in w.value for w in admin.warning))
        admin.text_input(key="vera_payment_link").set_value("https://mpago.la/Example123").run(); self.clean(admin)
        self.assertTrue(any("https://mpago.la/Example123" in x.value for x in admin.code))
        self.assertEqual(self.backend.rows[CLIENT]["app_metadata"],{})
        public=self.app()
        self.assertFalse(any(t.label=="Pagamentos" for t in public.tabs))
        self.assertFalse(public.get("link_button"))
    def test_expired_and_csv_recent_block(self):
        self.backend.rows[CLIENT]["app_metadata"]={KEY:grant({},"trial",datetime.now(timezone.utc)-timedelta(days=8))}
        expired=self.app(CLIENT)
        self.assertTrue(any("terminou" in x.value for x in expired.error))
        self.assertFalse(expired.radio)
        app=self.app(LEGACY)
        app.radio(key="vera_navigation").set_value("Análise CSV").run();self.clean(app)
        now=pd.Timestamp.now(tz="UTC")
        def csv_at(end):
            dates=pd.date_range(end=end,periods=70,freq="5min")
            return pd.DataFrame(dict(datetime=dates,open=[100.]*70,high=[101.]*70,low=[99.]*70,close=[100.5]*70)).to_csv(index=False).encode()
        app.file_uploader[0].set_value(("recent.csv",csv_at(now),"text/csv")).run();self.clean(app)
        self.assertTrue(any("24 horas" in e.value for e in app.error))
        app.file_uploader[0].set_value(("old.csv",csv_at(now-pd.Timedelta(days=3)),"text/csv")).run();self.clean(app)
        self.assertFalse(app.error)
        self.assertTrue(app.get("plotly_chart"))

if __name__=="__main__":unittest.main()

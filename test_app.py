"""Streamlit UI integration tests with isolated synthetic data and fake auth.

No production credentials, external requests, or real trades. Run with the
same installed dependencies as the published app.
"""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest
import market
import streaming

ROOT=Path(__file__).parent
ADMIN='admin@example.invalid'
APPROVED='approved@example.invalid'
PENDING='pending@example.invalid'
BLOCKED='blocked@example.invalid'
UNCONFIRMED='unconfirmed@example.invalid'


class Backend:
    def __init__(self):
        self.rows={em: {'id':em.split('@')[0],'email':em,'status':status,'created_at':'2026-01-01'} for em,status in [(ADMIN,'approved'),(APPROVED,'approved'),(PENDING,'pending'),(BLOCKED,'blocked'),(UNCONFIRMED,'approved')]}
    def client(self,url,key): return Client(self,key=='test-service')


class FakeAuth:
    def __init__(self,backend): self.backend=backend; self.current=None
    def get_user(self): return SimpleNamespace(user=self.current)
    def sign_in_with_password(self,credentials):
        em=credentials['email'].lower()
        if credentials['password']!='test-pass' or em not in self.backend.rows: raise ValueError('invalid')
        self.current=SimpleNamespace(email=em,id=self.backend.rows[em]['id'],email_confirmed_at=None if em==UNCONFIRMED else '2026-01-01')
    def sign_out(self): self.current=None
    def sign_up(self,credentials):
        em=credentials['email']; self.backend.rows[em]={'id':em.split('@')[0],'email':em,'status':'pending','created_at':'2026-01-01'}


class Client:
    def __init__(self,backend,service): self.backend=backend; self.service=service; self.auth=FakeAuth(backend)
    def table(self,name):
        assert name=='profiles'; return Query(self)


class Query:
    def __init__(self,client): self.client=client; self.match=None; self.want_single=False; self.updates=None
    def select(self,*args): return self
    def order(self,*args,**kwargs): return self
    def eq(self,col,value): self.match=(col,value); return self
    def single(self): self.want_single=True; return self
    def update(self,values):
        assert self.client.service; self.updates=values; return self
    def execute(self):
        rows=list(self.client.backend.rows.values())
        if not self.client.service:
            assert self.client.auth.current
            rows=[r for r in rows if r['id']==self.client.auth.current.id]
        if self.match: rows=[r for r in rows if r[self.match[0]]==self.match[1]]
        if self.updates:
            for r in rows: r.update(self.updates)
        return SimpleNamespace(data=rows[0].copy() if self.want_single and rows else [r.copy() for r in rows])


def candles(symbol,minutes,*args):
    now=pd.Timestamp.now(tz='UTC').floor(f'{minutes}min')
    dates=pd.date_range(end=now,periods=100,freq=f'{minutes}min')
    p=list(range(100,200)) if symbol not in ('ETH/USD','GBP/USD') else list(range(200,100,-1))
    return pd.DataFrame(dict(datetime=dates,open=p,high=[i+1 for i in p],low=[i-1 for i in p],close=p))


class AppIntegrationTest(unittest.TestCase):
    def setUp(self):
        st.cache_data.clear(); st.cache_resource.clear()
        self.backend=Backend()
        self.auth_mock=patch('supabase.create_client',side_effect=self.backend.client)
        self.market_mock=patch('market.fetch_market',side_effect=candles)
        self.catalog_mock=patch('market.fetch_forex_catalog',return_value=[{'symbol':p,'base':'','quote':'','group':'Major'} for p in market.CATALOG['Forex']])
        self.quote_mock=patch('market.fetch_twelve_quote',return_value=None)
        self.stream_mock=patch('streaming.LiveFeed')
        self.stream_cls=self.stream_mock.start(); self.addCleanup(self.stream_mock.stop)
        self.stream_cls.return_value.read.return_value=(None,'conectando')
        for m in (self.auth_mock,self.market_mock,self.catalog_mock,self.quote_mock):
            m.start(); self.addCleanup(m.stop)
        self.fetch=market.fetch_market
    def app(self,license=False):
        a=AppTest.from_file(str(ROOT/'app.py'),default_timeout=25)
        a.secrets.update({'SUPABASE_URL':'https://example.invalid','SUPABASE_ANON_KEY':'test-anon','SUPABASE_SERVICE_ROLE_KEY':'test-service','ADMIN_EMAIL':ADMIN,'TWELVE_DATA_API_KEY':'test-data','KRAKEN_EXTERNAL_LICENSE':license,'TWELVE_DATA_EXTERNAL_LICENSE':False})
        a.run(); self.clean(a); return a
    def clean(self,a): self.assertEqual([e.message for e in a.exception],[])
    def full_table(self,a): return next(df.value for df in a.dataframe if 'Abertura da vela alvo (Brasília)' in df.value.columns)
    def overview(self,a): return next(df.value for df in a.dataframe if 'Vela-alvo até' in df.value.columns)
    def login(self,a,email=ADMIN,password='test-pass'):
        a.text_input[0].set_value(email); a.text_input[1].set_value(password)
        next(b for b in a.button if b.label=='Entrar').click().run(); self.clean(a); return a
    def nav(self,a,page): a.radio[0].set_value(page).run(); self.clean(a)
    def test_login_wrong_password_and_signup(self):
        a=self.app(); self.login(a,password='incorrect'); self.assertTrue(any('Não foi possível entrar' in x.value for x in a.error)); self.assertEqual(self.fetch.call_count,0)
        fields={f.label:f for f in a.text_input}
        fields['Seu e-mail'].set_value('new@example.invalid'); fields['Crie uma senha (mínimo 8 caracteres)'].set_value('12345678'); fields['Repita a senha'].set_value('12345678')
        next(b for b in a.button if b.label=='Solicitar cadastro').click().run(); self.clean(a)
        self.assertEqual(self.backend.rows['new@example.invalid']['status'],'pending')
    def test_admin_monitor_alert_plot_compact_logout(self):
        a=self.login(self.app())
        self.assertTrue(any('ALTA (CALL)' in x.value for x in a.success)); self.assertIn('BAIXA (PUT)', ' '.join(self.overview(a).Leitura))
        plot=a.get('plotly_chart')[0]; spec=json.loads(plot.proto.spec)
        self.assertIn('VELA-ALVO',plot.proto.spec);self.assertTrue(spec['layout']['shapes']); self.assertTrue(any(t.get('name')=='Vela em formação' for t in spec['data']));self.assertTrue(a.toggle(key='monitor_auto_v41').value)
        self.assertIn('Vela-alvo até',self.overview(a).columns); self.assertIn('Abertura da vela alvo (Brasília)',self.full_table(a).columns)
        before=self.fetch.call_count
        a.toggle(key='compact_monitor').set_value(True).run(); self.clean(a)
        self.assertIn('VELA-ALVO',a.get('plotly_chart')[0].proto.spec);self.assertEqual(self.fetch.call_count,before)
        next(b for b in a.button if b.label=='Sair').click().run(); self.clean(a)
        self.assertTrue(any(b.label=='Entrar' for b in a.button)); self.assertFalse(a.radio)
    def test_multiasset_and_queue(self):
        a=self.login(self.app()); a.selectbox(key='simple_market').set_value('Forex').run(); self.clean(a)
        choices=market.CATALOG['Forex'][:20]
        a.multiselect[0].set_value(choices).run(); self.clean(a)
        frame=self.full_table(a)
        self.assertEqual(set(frame.Ativo),set(choices));self.assertGreaterEqual((frame.Leitura=='NA FILA').sum(),14)
        self.assertTrue(any('aguardam nova consulta' in x.value for x in a.info))
    def test_pending_blocked_unconfirmed_and_license(self):
        for em in (PENDING,BLOCKED,UNCONFIRMED):
            a=self.login(self.app(),em); self.assertTrue(a.error);self.assertFalse(a.radio)
        self.assertEqual(self.fetch.call_count,0)
        a=self.login(self.app(),APPROVED); self.assertNotIn('Administração',a.radio[0].options); self.assertNotIn('Usuários',a.radio[0].options)
        self.assertTrue(any('reservadas ao administrador' in x.value for x in a.info));self.assertEqual(self.fetch.call_count,0)
        self.nav(a,'Simulador de opções binárias'); self.assertTrue(a.button(key='demo_start'))
        a=self.login(self.app(license=True),APPROVED); self.assertEqual(a.selectbox(key='monitor_source').options,['Kraken']);self.assertTrue(a.dataframe)
    def test_admin_approve_and_block(self):
        a=self.login(self.app()); self.nav(a,'Administração')
        a.button(key='admin_pending').click().run(); self.clean(a);self.assertEqual(self.backend.rows[PENDING]['status'],'approved')
        a.button(key='admin_pending').click().run(); self.clean(a);self.assertEqual(self.backend.rows[PENDING]['status'],'blocked')
    def test_demo_full_and_export(self):
        a=self.login(self.app(),APPROVED); self.nav(a,'Simulador de opções binárias');a.button(key='demo_start').click().run();self.clean(a)
        self.assertEqual(a.session_state.demo_replay['cursor'],50)
        next(b for b in a.button if 'COMPRA' in b.label).click().run();self.clean(a)
        self.assertEqual(a.session_state.demo_replay['balance'],9900)
        next(b for b in a.button if 'Revelar' in b.label).click().run();self.clean(a)
        self.assertEqual(a.session_state.demo_replay['cursor'],51);self.assertEqual(len(a.session_state.demo_replay['trades']),1)
        self.assertTrue(a.get('download_button'))
    def test_csv_valid_and_invalid(self):
        a=self.login(self.app(),APPROVED);self.nav(a,'Análise CSV')
        a.file_uploader[0].set_value(('invalid.csv',b'foo,bar\n1,2\n','text/csv')).run();self.clean(a);self.assertTrue(a.error)
        df=candles('EUR/USD',5).iloc[:-1]
        a.file_uploader[0].set_value(('data.csv',df.to_csv(index=False).encode(),'text/csv')).run(); self.clean(a)
        self.assertTrue(a.get('plotly_chart'));self.assertTrue(a.get('download_button'))
    def test_demo_csv(self):
        a=self.login(self.app(),APPROVED);self.nav(a,'Simulador de opções binárias')
        next(x for x in a.radio if x.label=='Dados do exercício').set_value('Meu histórico CSV').run();self.clean(a)
        df=candles('EUR/USD',5).iloc[:-1]
        a.file_uploader[0].set_value(('replay.csv',df.to_csv(index=False).encode(),'text/csv')).run();self.clean(a)
        a.button(key='demo_start').click().run();self.clean(a);self.assertEqual(len(a.session_state.demo_replay['data']),99)
    def test_unavailable_asset_does_not_break_monitor(self):
        def unreliable(symbol,minutes,*args):
            if symbol=='ETH/USD': raise ValueError('Resposta inesperada da fonte.')
            return candles(symbol,minutes)
        self.fetch.side_effect=unreliable
        a=self.login(self.app());frame=self.full_table(a).set_index('Ativo')
        self.assertIn('INDISPONÍVEL',frame.loc['ETH/USD','Leitura'])
        self.assertIn('CALL',frame.loc['BTC/USD','Leitura'])
        self.assertTrue(a.get('plotly_chart'))
    def test_sound_and_no_duplicate_observation(self):
        a=self.login(self.app())
        a.checkbox(key='monitor_sound').set_value(True).run();self.clean(a)
        a.selectbox(key='simple_market').set_value('Forex').run();self.clean(a)
        self.assertTrue(a.get('audio'))
        count=len(a.session_state.monitor_history)
        a.run();self.clean(a)
        self.assertEqual(len(a.session_state.monitor_history),count)
        self.assertFalse(a.get('audio'))
    def test_simple_market_routes_automatically_and_preserves_settings(self):
        a=self.login(self.app())
        self.assertEqual(a.selectbox(key='simple_market').value,'Criptomoedas')
        for group in ('Forex','Ações (EUA)','Ouro','Petróleo'):
            a.selectbox(key='simple_market').set_value(group).run(); self.clean(a)
            self.assertEqual(a.session_state.monitor_snapshot['signature'][0],'Twelve Data')
            self.assertEqual(a.selectbox(key='monitor_period').value,'5 minutos')
            self.assertTrue(a.multiselect[0].value)
        a.selectbox(key='simple_market').set_value('Criptomoedas').run(); self.clean(a)
        self.assertEqual(a.selectbox(key='monitor_source').value,'Kraken')
        self.assertTrue(any(b.label=='Atualizar análise' for b in a.button))
        self.assertTrue(any(e.label=='Configurações avançadas' for e in a.expander))
    def test_empty_selection_and_missing_key(self):
        a=self.login(self.app())
        a.multiselect[0].set_value([]).run(); self.clean(a)
        self.assertTrue(any('pelo menos um ativo' in i.value for i in a.info))
        a.secrets['TWELVE_DATA_API_KEY']=''
        a.selectbox(key='simple_market').set_value('Forex').run(); self.clean(a)
        self.assertTrue(any('TWELVE_DATA_API_KEY' in i.value for i in a.info))
    def test_forming_quote_separate_from_closed_indicators(self):
        def closed_only(symbol,minutes,*args):
            return candles(symbol,minutes).iloc[:-1]
        def quote(symbol,minutes,key,observed_at):
            df=candles(symbol,minutes).tail(1).copy()
            df.loc[:,['open','high','low','close']]=[200,251,199,250]
            return df
        self.fetch.side_effect=closed_only
        market.fetch_twelve_quote.side_effect=quote
        a=self.login(self.app());a.selectbox(key='simple_market').set_value('Forex').run();self.clean(a)
        spec=json.loads(a.get('plotly_chart')[0].proto.spec)
        self.assertTrue(any(t.get('name')=='Vela em formação' for t in spec['data']))
        self.assertTrue(any('Último preço recebido' in m.label and m.value=='250' for m in a.metric))
        self.assertEqual(a.session_state.monitor_snapshot['fetched'][0][1]['closed'].close.iloc[-1],198)
        self.assertTrue(market.fetch_twelve_quote.called)
    def test_terminal_chart_controls_and_live_price_marker(self):
        a=self.login(self.app())
        spec=json.loads(a.get('plotly_chart')[0].proto.spec)
        layout=spec['layout']
        self.assertEqual(layout['dragmode'],'pan')
        self.assertTrue(layout['xaxis']['showspikes'])
        self.assertEqual(layout['yaxis']['side'],'right')
        self.assertGreaterEqual(layout['height'],550)
        self.assertTrue(any(s.get('type')=='line' and s.get('yref')=='y' for s in layout['shapes']))
        self.assertTrue(any('Fecha ' in item.get('text','') for item in layout['annotations']))
        self.assertFalse(a.toggle(key='chart_overlays').value)
        self.assertFalse(any(t.get('name')=='EMA 9' for t in spec['data']))
        a.toggle(key='chart_overlays').set_value(True).run();self.clean(a)
        spec=json.loads(a.get('plotly_chart')[0].proto.spec)
        self.assertTrue(any(t.get('name')=='EMA 9' for t in spec['data']))
        self.assertEqual(a.session_state.monitor_snapshot['fetched'][0][1]['closed'].close.iloc[-1],198)
    def test_stream_updates_current_candle_without_altering_closed_analysis(self):
        def get_bar(symbol,minutes):
            now=pd.Timestamp.now(tz="UTC")
            start=now.floor(f"{minutes}min")
            return streaming.LiveBar(symbol,minutes,start,200,254,199,251,now,None),"ativo"
        self.stream_cls.return_value.read.side_effect=get_bar
        a=self.login(self.app());self.clean(a)
        self.assertTrue(any("Transmissão ativa" in c.value for c in a.caption))
        self.assertTrue(any(m.label.startswith("Último preço") and m.value=="251" for m in a.metric))
        self.assertEqual(a.session_state.monitor_snapshot["fetched"][0][1]["closed"].close.iloc[-1],198)
        count=self.fetch.call_count
        a.run();self.clean(a)
        self.assertEqual(self.fetch.call_count,count)
        a.toggle(key="monitor_auto_v41").set_value(False).run();self.clean(a)
        self.assertFalse(any("Transmissão ativa" in c.value for c in a.caption))
    def test_twelve_stream_uses_observed_ticks_only(self):
        def get_bar(symbol,minutes):
            if symbol!="EUR/USD": return None,"indisponível"
            now=pd.Timestamp.now(tz="UTC")
            return streaming.LiveBar(symbol,minutes,now.floor(f"{minutes}min"),200,255,199,252,now,now,True),"ativo"
        self.stream_cls.return_value.read.side_effect=get_bar
        a=self.login(self.app())
        a.selectbox(key="simple_market").set_value("Forex").run();self.clean(a)
        spec=json.loads(a.get("plotly_chart")[0].proto.spec)
        self.assertTrue(any(t.get("name")=="Vela parcial dos preços recebidos" for t in spec["data"]))
        self.assertEqual(a.session_state.monitor_snapshot["fetched"][0][1]["closed"].close.iloc[-1],198)
    def test_stale_market(self):
        def stale(symbol,minutes,*args):
            df=candles(symbol,minutes);df['datetime']-=pd.Timedelta(hours=2);return df
        self.fetch.side_effect=stale
        a=self.login(self.app());self.assertTrue((self.full_table(a).Leitura=='AGUARDAR').all())
        self.assertNotIn('VELA-ALVO',a.get('plotly_chart')[0].proto.spec)

if __name__=='__main__': unittest.main()

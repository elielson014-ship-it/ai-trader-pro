import os
import math
import time
import re
import secrets
import json
from html import escape as html_escape
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import nullcontext
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from supabase import create_client
from demo import INITIAL_BALANCE, synthetic_candles, new_replay, visible, register_choice, advance, rate, monitor_observe, alert_wav, replay_reading
from alerting import alert_direction, target_timing, LABELS, MIN_CONFLUENCE, TOTAL_CONFLUENCES, valid_record
from quota import MAX_WATCHLIST, RequestBudget, LocalQuotaWait
from persistence import AccountStore, clean_preferences, pref_key, merge_history
from streaming import LiveFeed, TWELVE_TRIAL
from mobile_camera import show_camera_analysis
from memberships import KEY as MEMBERSHIP_KEY, PRICE_BRL, access_status, plan_of, can_trial, grant as grant_membership
from academy_payments import PRODUCT, DESCRIPTION, APP_URL, valid_payment_link, payment_message, estimated_receipt
from market import ProviderRateLimit, CATALOG, KRAKEN, INTERVALS, fetch_market, fetch_forex_catalog, closed_candles, freshness, indicators, assessment, historical_check, market_snapshot, forming_candle, fetch_twelve_quote, trigger_description, strong_confluence

st.set_page_config(page_title="V.E.R.A IA", page_icon="🔮", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
/* V.E.R.A IA — midnight / violet / ruby */
:root{--vera-bg:#0c0914;--vera-panel:#17111f;--vera-panel-2:#21152c;--vera-purple:#b66bff;--vera-red:#f43f5e;--vera-border:#3c2949;--vera-muted:#b3a5c2}
html,body,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:var(--vera-bg);color:#f5effa}
[data-testid="stHeader"]{background:#0c0914ee}
.block-container{max-width:1740px;padding-top:3.7rem;padding-bottom:2rem}
[data-testid="stSidebar"]{background:linear-gradient(175deg,#191021 0%,#100c17 44%,#100c17 100%);border-right:1px solid #31233d}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.35rem}
.brand{display:flex;align-items:center;gap:11px;margin:3px 0 10px}
.brand-icon{background:linear-gradient(140deg,#803de2,#e52c58);color:#fff;border:1px solid #d970ef;box-shadow:0 5px 18px #9d35e436;border-radius:12px;width:42px;height:42px;display:grid;place-items:center;flex-shrink:0;font-size:25px;font-weight:900}
.brand-name{font-size:1.17rem;font-weight:850;letter-spacing:.04em;color:#fff;white-space:nowrap}
.brand-name span{color:#ff698a}
.vera-nav-label{color:#a997b8;font-size:.73rem;letter-spacing:.08em;text-transform:uppercase;font-weight:700;padding:12px 0 2px}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"]{gap:4px}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:9px 10px;border:1px solid transparent;border-radius:8px;margin:0;min-height:38px;color:#d4c5df;transition:background .16s,border-color .16s}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#251831;border-color:#3a2949}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:linear-gradient(100deg,#34204b,#291527);border-color:#653c82;box-shadow:inset 3px 0 #eb4c79;color:#fff}
[data-testid="stSidebar"] [data-testid="stRadio"] label:focus-within{outline:2px solid #b66bff;outline-offset:1px}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{font-weight:640;font-size:.89rem}
[data-testid="stSidebar"] [data-testid="stExpander"]{border:1px solid #3a2946;border-radius:9px;background:#18101f}
[data-testid="stSidebar"] [data-testid="stExpander"] summary{font-weight:650}
[data-testid="stMetric"]{padding:15px 17px;background:linear-gradient(135deg,#21172c,#17111f);border:1px solid #3a2a49;border-radius:12px;min-height:92px}
[data-testid="stMetricLabel"]{color:#c5b6d2;font-size:.83rem}
[data-testid="stMetricValue"]{color:#fff;font-size:clamp(1.2rem,2vw,1.65rem);font-weight:750;letter-spacing:-.04em}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:12px}
.stButton button,.stDownloadButton button,.stFormSubmitButton button{border:1px solid #694582;border-radius:9px;font-weight:700;background:#241733;color:#fbf3ff;transition:background .16s,border-color .16s;min-height:40px}
.stButton button:hover,.stDownloadButton button:hover,.stFormSubmitButton button:hover{background:#382349;border-color:#bd80ff;color:#fff}
.stButton button[kind="primary"],.stFormSubmitButton button[kind="primary"]{background:linear-gradient(110deg,#8038d2,#d43262);border-color:#bd65ef;color:#fff}
.stButton button[kind="primary"]:hover,.stFormSubmitButton button[kind="primary"]:hover{background:linear-gradient(110deg,#9747e6,#e94173)}
.stButton button:disabled{opacity:.62}
.hero{background:radial-gradient(ellipse at 94% 0%,#55204d 0%,transparent 65%),linear-gradient(120deg,#241633,#15101e);border:1px solid #55336c;border-radius:14px;padding:20px 24px}
.hero h1{font-size:clamp(1.5rem,2.5vw,2.1rem);font-weight:800;color:#fff;line-height:1.15;margin:0 0 8px;letter-spacing:-.035em}
.hero p{margin:0;color:#d1bedf;line-height:1.45}
.demo-strip{background:#271229;border:1px solid #74335c;border-radius:11px;color:#f9a8d4;padding:11px 16px;font-size:.83rem;font-weight:700;letter-spacing:.035em;margin-bottom:12px}
[data-testid="stTabs"] button{color:#e8d5f6;font-weight:700}
[data-testid="stTabs"] button[aria-selected="true"]{color:#ff88a6;border-bottom-color:#f43f5e}
[data-testid="stDataFrame"],[data-testid="stTable"]{border-radius:10px;overflow:hidden}
[data-testid="stAlert"]{border-radius:10px}
/* Original home area and practical navigation shortcuts. */
.st-key-vera_dashboard{max-width:1250px;margin-inline:auto}
.vera-home-banner{position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(110deg,#21142f 0%,#1a1224 57%,#32142a 100%);border:1px solid #4e325c;border-radius:17px;display:flex;align-items:center;justify-content:space-between;gap:24px;padding:27px 30px;min-height:168px}
.vera-home-banner::after{content:"";position:absolute;right:10%;top:-96px;width:220px;height:220px;border:1px solid #cc70f12b;border-radius:36px;transform:rotate(45deg);background:linear-gradient(135deg,#a34ff41f,#ee426b10);z-index:-1}
.vera-home-banner h1{margin:0 0 9px;font-size:clamp(1.9rem,3vw,2.75rem);color:#fff;letter-spacing:-.045em;line-height:1.12;font-weight:820}
.vera-home-banner p{max-width:540px;margin:0;color:#dacde3;line-height:1.5;font-size:.98rem}
.vera-home-mark{display:grid;place-items:center;color:#fff;background:linear-gradient(140deg,#8540e0,#d92861);border:1px solid #cb70eb;box-shadow:0 15px 44px #a43be34a;width:82px;height:82px;border-radius:22px;font-size:44px;flex-shrink:0;margin-right:20px}
.vera-home-section h2{font-size:1.27rem;font-weight:760;margin:8px 0 0;color:#fff}
.vera-home-section p{color:#ac9abf;font-size:.88rem;margin:4px 0}
[class*="st-key-vera_tile_"]{background:linear-gradient(150deg,#1c1427,#15101d);border-radius:13px;transition:background .16s}
[class*="st-key-vera_tile_"]:hover{background:linear-gradient(150deg,#2a1b37,#1c1426)}
.vera-tile{min-height:113px;padding:2px 2px 0}
.vera-tile-icon{display:inline-grid;place-items:center;width:38px;height:38px;border-radius:9px;background:#34204b;color:#db9cff;border:1px solid #55336d;font-size:23px;font-weight:740;margin:0 0 11px}
.vera-tile.ruby .vera-tile-icon{background:#3b182b;color:#ff8baa;border-color:#68334b}
.vera-tile h3{font-size:1rem;font-weight:760;color:#fff;margin:0 0 5px;line-height:1.2}
.vera-tile p{font-size:.83rem;color:#bcaec8;margin:0;line-height:1.45}
@media(max-width:760px){.block-container{padding:3.7rem .85rem 1.2rem}.hero{padding:16px}.brand-name{font-size:1.05rem}.vera-home-banner{padding:21px 18px;gap:10px;min-height:140px}.vera-home-mark{width:58px;height:58px;border-radius:15px;font-size:29px;margin-right:0}.vera-home-banner h1{font-size:1.8rem}.vera-home-banner p{font-size:.86rem}.vera-tile{min-height:auto}}
</style>
""",unsafe_allow_html=True)

def secret(k):
    try: return st.secrets[k]
    except Exception: return os.getenv(k)

URL, ANON, SERVICE = secret("SUPABASE_URL"), secret("SUPABASE_ANON_KEY"), secret("SUPABASE_SERVICE_ROLE_KEY")
ADMIN = str(secret("ADMIN_EMAIL") or "").strip().lower()
DATA_KEY = str(secret("TWELVE_DATA_API_KEY") or "")
# Only enable after checking data rights separately for both providers.
SHARE_TWELVE = str(secret("TWELVE_DATA_EXTERNAL_LICENSE") or "").lower() == "true"
SHARE_KRAKEN = str(secret("KRAKEN_EXTERNAL_LICENSE") or "").lower() == "true"
BRASIL = ZoneInfo("America/Sao_Paulo")

def brand():
    st.markdown('<div class="brand"><div class="brand-icon">◆</div><div class="brand-name">V.E.R.A <span>IA</span></div></div>',unsafe_allow_html=True)

def hero(title, description):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{description}</p></div>',unsafe_allow_html=True)

def logout(discard=False):
    if not discard and "remember_monitor_settings" in globals():
        remember_monitor_settings()
        flush_account_state(force=True)
        if (st.session_state.get("vera_dirty_history") or st.session_state.get("vera_dirty_prefs")
            or (st.session_state.get("vera_storage_error") and st.session_state.get("vera_monitor_preferences"))):
            st.session_state["vera_logout_warning"]=True
            return
    try: st.session_state.auth_api.auth.sign_out()
    except Exception: pass
    st.session_state.clear()

def get_verified_user():
    try: return st.session_state.auth_api.auth.get_user().user
    except Exception: return None

if not all([URL, ANON, SERVICE, ADMIN]):
    brand()
    st.error("Login ainda não configurado. Confira as quatro configurações Supabase nos Secrets do Streamlit.")
    st.stop()
try:
    if "auth_api" not in st.session_state:
        st.session_state.auth_api=create_client(URL, ANON)
    auth=st.session_state.auth_api
except Exception:
    st.error("Não foi possível iniciar o Supabase. Confira as configurações privadas.")
    st.stop()

user=get_verified_user() if st.session_state.get("signed_in") else None
if not user:
    st.session_state.signed_in=False
    brand()
    st.markdown('<div class="vera-home-banner"><div><h1>V.E.R.A IA Academy</h1><p>Aprenda a interpretar velas e indicadores com exercícios didáticos, sem dinheiro real. Solicite 7 dias de demonstração.</p></div><div class="vera-home-mark" aria-hidden="true">◆</div></div>',unsafe_allow_html=True)
    left,right=st.columns([1.35,1],gap="large")
    with left:
        st.subheader("Estude gráficos com autonomia")
        st.markdown("Identifique o corpo e os pavios de cada vela, explore médias móveis e compare indicadores em cenários fictícios ou históricos próprios.")
        example=synthetic_candles("Laboratório",5,2401,count=42)
        preview=go.Figure(go.Candlestick(x=list(range(1,len(example)+1)),open=example.open,high=example.high,low=example.low,close=example.close,
            increasing_line_color="#22c55e",decreasing_line_color="#ef4444"))
        preview.update_layout(template="plotly_dark",paper_bgcolor="#17111f",plot_bgcolor="#0c0914",height=245,
            margin=dict(l=6,r=8,t=8,b=25),xaxis=dict(rangeslider_visible=False,showgrid=False,title="Vela fictícia"),yaxis=dict(side="right",gridcolor="#291b39"))
        st.plotly_chart(preview,width="stretch",config={"displayModeBar":False,"displaylogo":False},key="vera_public_preview")
        st.caption("Exemplo didático com dados sintéticos. Não representa preços de mercado.")
        st.markdown("**O que está incluído na edição educacional**")
        st.markdown("- Laboratório interativo de velas\n- Indicadores e análise histórica via CSV\n- Material de estudo e conta individual")
    with right:
        with st.container(border=True):
            st.markdown("### Demonstração de 7 dias")
            st.markdown("**Preço de lançamento previsto: "+PRICE_BRL+" / mês**")
            st.caption("Solicite seu cadastro gratuito. A demonstração começa quando aprovada. Ainda não há cobrança ou renovação automática.")
        t1,t2=st.tabs(["Entrar","Solicitar demonstração"])
        with t1:
            with st.form("login", clear_on_submit=True):
                em=st.text_input("E-mail")
                pw=st.text_input("Senha",type="password")
                submit=st.form_submit_button("Entrar",type="primary",width="stretch")
            if submit:
                try:
                    auth.auth.sign_in_with_password({"email":em.strip(),"password":pw})
                    st.session_state.signed_in=True
                    st.rerun()
                except Exception: st.error("Não foi possível entrar. Confira os dados e a confirmação de e-mail.")
        with t2:
            with st.form("signup", clear_on_submit=True):
                email2=st.text_input("Seu e-mail")
                p1=st.text_input("Crie uma senha (mínimo 8 caracteres)",type="password")
                p2=st.text_input("Repita a senha",type="password")
                st.caption("O e-mail é usado para autenticação e administração do acesso. Não forneça credenciais de corretoras.")
                submit2=st.form_submit_button("Solicitar cadastro",width="stretch")
            if submit2:
                if len(p1)<8 or p1!=p2: st.error("Use pelo menos 8 caracteres e confirme a mesma senha.")
                else:
                    try:
                        create_client(URL,ANON).auth.sign_up({"email":email2.strip(),"password":p1})
                        st.success("Solicitação recebida. Confirme seu e-mail, se solicitado, e aguarde a liberação da demonstração.")
                    except Exception: st.error("Não foi possível concluir o cadastro.")
        st.caption("Produto educacional em fase de validação. Sem conexão com corretoras, recomendações de operações reais ou promessa de rendimento. • Versão 5.8")
    st.stop()

email=(getattr(user,"email","") or "").lower()
is_admin=bool(email==ADMIN and getattr(user,"email_confirmed_at",None))
def check_access(current_user):
    if not current_user or not getattr(current_user,"email_confirmed_at",None):
        return "pending"
    if (getattr(current_user,"email","") or "").lower()==ADMIN:
        return "admin"
    try:
        status=auth.table("profiles").select("status").eq("id",current_user.id).single().execute().data["status"]
        return access_status(status,getattr(current_user,"app_metadata",{}) or {})
    except Exception: return "pending"

access=check_access(user)
with st.sidebar:
    brand()
    st.caption("Administrador" if is_admin else "V.E.R.A IA Academy")
    if not is_admin:
        membership=plan_of(getattr(user,"app_metadata",{}) or {})
        if membership:
            st.caption(("Demonstração" if membership["kind"]=="trial" else "Acesso mensal")+" · até "+membership["expires_at"].astimezone(BRASIL).strftime("%d/%m/%Y %H:%M"))
if access not in ("admin","approved"):
    with st.sidebar:
        st.write(email)
        st.button("Sair",on_click=logout,width="stretch")
    st.error({"blocked":"Acesso bloqueado.","expired":"Seu período de acesso terminou. Solicite a renovação ao administrador."}.get(access,"Seu cadastro está aguardando aprovação ou confirmação de e-mail."))
    st.stop()
if st.session_state.get("analysis_owner") != str(user.id):
    for k in list(st.session_state.keys()):
        if pref_key(k) or k.startswith(("vera_storage_","vera_dirty_")) or k in (
            "demo_replay","demo_meta","monitor_history","monitor_last_raw","last_forex_catalog",
            "monitor_snapshot","monitor_quote_v41","stream_auth_v43","vera_monitor_preferences","vera_logout_warning","vera_chart_channel","vera_lab_seed"):
            st.session_state.pop(k,None)
    st.session_state.analysis_owner=str(user.id)


def merge_restored_history(restored):
    local=st.session_state.setdefault("monitor_history",{})
    for key,item in restored.items():
        previous=local.get(key,{})
        # Opening samples are only in memory; preserve them if the direction agrees.
        samples={k:v for k,v in previous.items() if k.startswith("_")} if previous.get("Leitura")==item.get("Leitura") else {}
        local[key]={**item,**samples}


def initialize_account_storage(force=False):
    state=st.session_state
    if state.get("vera_storage_loaded"): return
    if not force and time.monotonic()<state.get("vera_storage_retry_at",0): return
    try:
        store=state.get("vera_storage_store")
        if store is None:
            store=AccountStore(create_client(URL,SERVICE).storage,str(user.id))
            state["vera_storage_store"]=store
        prefs,history=store.load()
        local_prefs=clean_preferences(state.get("vera_monitor_preferences",{}))
        local_history=dict(state.get("monitor_history",{}))
        # A recovered account's settings override any temporary defaults.
        restored=prefs or local_prefs
        for key in list(state.keys()):
            if pref_key(key): state.pop(key,None)
        state["vera_monitor_preferences"]=dict(restored)
        if "vera_navigation" in restored:
            state["vera_navigation"]=restored["vera_navigation"]
        # Merge, rather than replace, pending unsaved records and outcomes.
        combined=merge_history(history,local_history)
        merge_restored_history(combined)
        local_delta={key for key,item in combined.items() if key not in history or item!=history[key]}
        state.setdefault("vera_dirty_history",set()).update(local_delta)
        state["vera_dirty_prefs"]={} if prefs else dict(local_prefs)
        state["vera_storage_loaded"]=True
        state["vera_storage_error"]=False
    except Exception:
        state["vera_storage_loaded"]=False
        state["vera_storage_error"]=True
        state["vera_storage_retry_at"]=time.monotonic()+15


def flush_account_state(force=False):
    state=st.session_state
    if not state.get("vera_storage_loaded"): return
    keys=set(state.get("vera_dirty_history",set()))
    pref_patch=dict(state.get("vera_dirty_prefs",{}))
    if not keys and not pref_patch: return
    if not force and time.monotonic()<state.get("vera_storage_retry_at",0): return
    history=state.get("monitor_history",{})
    try:
        prefs,saved=state["vera_storage_store"].save(pref_patch,{k:history[k] for k in keys if k in history})
        merge_restored_history(saved)
        state["vera_monitor_preferences"]={**prefs,**state.get("vera_monitor_preferences",{})}
        state["vera_dirty_history"]=set()
        state["vera_dirty_prefs"]={}
        state["vera_storage_error"]=False
        state["vera_logout_warning"]=False
    except Exception:
        state["vera_storage_error"]=True
        state["vera_storage_retry_at"]=time.monotonic()+10


def remember_monitor_settings():
    state=st.session_state
    stored=dict(state.get("vera_monitor_preferences",{}))
    current=clean_preferences({key:state[key] for key in list(state.keys()) if pref_key(key)})
    patch={key:value for key,value in current.items() if stored.get(key)!=value}
    if patch:
        stored.update(patch)
        state["vera_monitor_preferences"]=stored
        if state.get("vera_storage_loaded"):
            state.setdefault("vera_dirty_prefs",{}).update(patch)
    flush_account_state()


def monitor_pref(key, default):
    return st.session_state.get("vera_monitor_preferences",{}).get(key,default)


initialize_account_storage()

def navigation_pages(admin):
    if admin:
        return ["Visão geral","Monitor de mercado","Analisar gráfico por foto","Simulador de opções binárias","Laboratório de velas","Análise CSV","Metodologia","Administração"]
    # The Academy is a study tool, not a live directional signal service.
    return ["Visão geral","Laboratório de velas","Análise CSV","Metodologia"]

def open_vera_page(destination):
    if destination in navigation_pages(is_admin):
        st.session_state["vera_navigation"]=destination
        remember_monitor_settings()

pages=navigation_pages(is_admin)
if st.session_state.get("vera_navigation") not in pages:
    st.session_state.pop("vera_navigation",None)
with st.sidebar:
    st.markdown('<div class="vera-nav-label">Menu</div>',unsafe_allow_html=True)
    page=st.radio("Navegação",pages,index=None if "vera_navigation" in st.session_state else 0,key="vera_navigation",label_visibility="collapsed",
        format_func=lambda name: {
            "Visão geral":"⌂  Visão geral","Monitor de mercado":"↗  Mercado ao vivo","Analisar gráfico por foto":"📷  Analisar foto",
            "Simulador de opções binárias":"◇  Simulador","Laboratório de velas":"◇  Laboratório de velas","Análise CSV":"▤  Histórico CSV",
            "Metodologia":"?  Metodologia","Administração":"♙  Usuários"
        }[name],on_change=remember_monitor_settings)
    st.divider()
    with st.expander("Minha conta"):
        st.write(email)
        if st.session_state.get("vera_storage_error"):
            st.warning("Armazenamento indisponível. Alterações ainda não sincronizadas.")
            if st.button("Tentar sincronizar",key="vera_storage_retry",width="stretch"):
                st.session_state["vera_storage_retry_at"]=0
                st.rerun()
        elif st.session_state.get("vera_storage_loaded"):
            st.caption("Configurações e sinais salvos na conta.")
        if st.session_state.get("vera_logout_warning"):
            st.warning("Há alterações não salvas. Tente sincronizar antes de sair.")
            st.button("Sair sem salvar",on_click=logout,args=(True,),width="stretch")
        st.button("Sair",on_click=logout,width="stretch")
    st.caption("V.E.R.A IA · Versão 5.8")
remember_monitor_settings()

def chart(d, title, compact=False, target_zone=None, forming=None, minutes=None,
          terminal=False, overlays=True, closing_at=None, chart_key=None, forming_sampled=False):
    # Local naive display coordinates make every trace, cursor and time marker
    # use precisely the same Brasília clock even for UTC feeds.
    dated="datetime" in d.columns
    def local_time(series):
        return series.dt.tz_convert(BRASIL).dt.tz_localize(None)
    def local_stamp(value):
        return value.tz_convert(BRASIL).tz_localize(None)
    x=local_time(d.datetime) if dated else d.index
    live=forming is not None and not forming.empty
    latest=float(forming.close.iloc[-1] if live else d.close.iloc[-1])
    # Enough decimals for both Forex and low-priced digital currencies.
    spread=float(d.high.tail(35).max()-d.low.tail(35).min())
    magnitude=abs(latest)
    digits=max(2,min(8,int(max(0,-math.floor(math.log10(max(magnitude,1e-12)))))+4))
    if 10 <= magnitude < 1000: digits=3
    elif magnitude>=1000: digits=2
    if spread>0: digits=max(digits,min(8,max(0,2-math.floor(math.log10(spread)))))
    price_text=f"{latest:.{digits}f}"
    up,down="#22c55e","#ef4444"
    bg="#0b1422"
    f=go.Figure()
    def candles(frame, timestamps, name, provisional=False):
        texts=[]
        for stamp,(_,row) in zip(timestamps,frame.iterrows()):
            dt=stamp.strftime("%d/%m · %H:%M") if dated else f"Vela {stamp+1}"
            texts.append(f"<b>{name}</b><br>{dt}<br>Abertura: {row.open:.{digits}f}<br>Máxima: {row.high:.{digits}f}<br>Mínima: {row.low:.{digits}f}<br>{'Último preço' if provisional else 'Fechamento'}: {row.close:.{digits}f}")
        f.add_trace(go.Candlestick(x=timestamps,open=frame.open,high=frame.high,low=frame.low,close=frame.close,
            name=name,text=texts,hoverinfo="text",
            increasing_line_color="#86efac" if provisional else up,
            decreasing_line_color="#fca5a5" if provisional else down,
            increasing_fillcolor="rgba(34,197,94,.65)" if provisional else up,
            decreasing_fillcolor="rgba(239,68,68,.65)" if provisional else down,
            line_width=1.5 if provisional else 1))
    candles(d,x,"Velas fechadas")
    if live:
        # Only actual, separately validated provider OHLC belongs in this trace.
        candles(forming,local_time(forming.datetime),"Vela parcial dos preços recebidos" if forming_sampled else "Vela em formação",True)
    if overlays:
        for name,color in [("EMA 9","#53bdfa"),("EMA 21","#edc45c"),("Banda superior","#6e809f"),("Banda inferior","#6e809f")]:
            if compact and "Banda" in name: continue
            f.add_trace(go.Scatter(x=x,y=d[name],name=name,mode="lines",line=dict(color=color,width=1.15,dash="dot" if "Banda" in name else "solid"),hovertemplate=f"{name}: %{{y:.{digits}f}}<extra></extra>"))
    f.update_layout(template="plotly_dark",paper_bgcolor=bg,plot_bgcolor=bg,
        height=380 if compact else (550 if terminal else 460),
        margin=dict(l=8,r=76,t=50,b=78 if overlays else 52),
        showlegend=overlays,
        legend=dict(orientation="h",y=-.13,x=0,font=dict(size=10),bgcolor="rgba(0,0,0,0)"),
        hovermode="closest",hoverlabel=dict(bgcolor="#142337",font_color="#ecf5ff",bordercolor="#37506b"),
        dragmode="pan",font=dict(color="#a3b4ca",size=11),
        xaxis=dict(rangeslider=dict(visible=False),showgrid=True,gridcolor="#1b2a3c",zeroline=False,
            showline=True,linecolor="#304056",showspikes=True,spikemode="across",spikesnap="cursor",spikecolor="#91a7c2",spikedash="dot",spikethickness=1,
            tickformat="%d/%m %H:%M" if dated and minutes and minutes>=60 else ("%H:%M" if dated else None),
            hoverformat="%d/%m %H:%M" if dated else None,nticks=6 if compact else 9),
        yaxis=dict(side="right",showgrid=True,gridcolor="#1b2a3c",zeroline=False,showline=True,linecolor="#304056",
            showspikes=True,spikemode="across",spikesnap="cursor",spikecolor="#91a7c2",spikedash="dot",spikethickness=1,
            tickformat=f".{digits}f",nticks=8 if compact else 10),
        uirevision=chart_key or str(title),title=None,
        modebar=dict(bgcolor="rgba(11,20,34,.88)",color="#a3b4ca",activecolor="#36dcb1"))
    # The line may represent a historical close, not a current tradable quote.
    price_color="#39d5b0" if live else "#859bb6"
    f.add_shape(type="line",xref="paper",x0=0,x1=1,yref="y",y0=latest,y1=latest,
        line=dict(color=price_color,width=1,dash="dot"),layer="above")
    f.add_annotation(xref="paper",x=1,xanchor="right",yref="y",y=latest,yanchor="middle",
        text=price_text,showarrow=False,bgcolor=price_color,borderpad=4,font=dict(color="#07151b",size=11))
    if dated and target_zone is not None:
        opening,closing,direction=target_zone
        lo,hi=local_stamp(opening),local_stamp(closing)
        color=up if direction=="CALL" else down
        # Highlight only the actual analysis interval; no imaginary future candles.
        f.add_shape(type="rect",xref="x",yref="paper",x0=lo,x1=hi,y0=0,y1=1,
            fillcolor=color,opacity=.09,line=dict(color=color,width=1),layer="below")
        f.add_annotation(x=lo+(hi-lo)/2,y=1,xref="x",yref="paper",
            text="VELA-ALVO · "+direction,xanchor="center",yanchor="top",
            showarrow=False,font=dict(color=color,size=10),bgcolor=bg,borderpad=3)
    if dated and closing_at is not None:
        hi=local_stamp(closing_at)
        f.add_shape(type="line",xref="x",x0=hi,x1=hi,yref="paper",y0=0,y1=1,
            line=dict(color="#e7bd6d",width=1.3,dash="dash"),layer="above")
        f.add_annotation(xref="x",x=hi,yref="paper",y=0,xanchor="right",yanchor="bottom",
            text="Fecha "+hi.strftime("%H:%M"),showarrow=False,
            bgcolor="#3a3021",font=dict(color="#ffe1a3",size=10),borderpad=3)
    if terminal and dated and minutes:
        step=pd.Timedelta(minutes=minutes)
        # Load the historical series but initially zoom to a readable window.
        visible_count=22 if compact else 36
        left=x.iloc[max(0,len(x)-visible_count)]-step*.65
        right=(local_time(forming.datetime).iloc[-1] if live else x.iloc[-1])+step*2.9
        if closing_at is not None: right=max(right,local_stamp(closing_at)+step*1.7)
        f.update_xaxes(range=[left,right])
        # Size the price scale for the visible candles, not the hidden older
        # history; this keeps recent real market movements legible.
        window=d.tail(visible_count)
        limits=[float(window.low.min()),float(window.high.max())]
        if live: limits.extend([float(forming.low.min()),float(forming.high.max())])
        if overlays:
            names=["EMA 9","EMA 21"] if compact else ["EMA 9","EMA 21","Banda superior","Banda inferior"]
            for name in names:
                for value in (window[name].min(),window[name].max()):
                    if pd.notna(value) and math.isfinite(float(value)): limits.append(float(value))
        lower,upper=min(limits),max(limits)
        pad=max((upper-lower)*.12,abs(latest)*.00002,1e-10)
        f.update_yaxes(range=[lower-pad,upper+pad])
    st.plotly_chart(f,width="stretch",key=chart_key,config={
        "displaylogo":False,"displayModeBar":True,"scrollZoom":True,
        "modeBarButtonsToRemove":["select2d","lasso2d","toggleSpikelines"],
        "responsive":True,
    })

def automatic_levels(d):
    """Conservative swing levels from closed bars only, for visual context."""
    import numpy as np
    if d is None or len(d)<18 or "datetime" not in d.columns: return {"support":[],"resistance":[],"lta":[],"ltb":[]}
    x=d.tail(90).reset_index(drop=True)
    hi=x.high.to_numpy(dtype=float);lo=x.low.to_numpy(dtype=float)
    piv_hi=[i for i in range(3,len(x)-3) if hi[i]>=max(hi[i-3:i]) and hi[i]>max(hi[i+1:i+4])]
    piv_lo=[i for i in range(3,len(x)-3) if lo[i]<=min(lo[i-3:i]) and lo[i]<min(lo[i+1:i+4])]
    scale=float(np.nanmedian(x.high-x.low))
    if not np.isfinite(scale) or scale<=0: scale=max(float(x.close.iloc[-1])*0.0001,1e-9)
    def levels(points,values):
        groups=[]
        for i in reversed(points):
            v=float(values[i])
            if not np.isfinite(v):continue
            if all(abs(v-g)>scale*0.75 for g in groups):groups.append(v)
            if len(groups)==2:break
        return groups
    def trend(points,values,rising):
        if len(points)<2:return []
        # Prefer two recent swings in the correct direction, not arbitrary endpoints.
        for j in range(len(points)-1,0,-1):
            b=points[j]
            for k in range(j-1,max(-1,j-8),-1):
                a=points[k]
                if (values[b]>values[a])==rising and values[b]!=values[a]:
                    return [{"time":int(pd.Timestamp(x.datetime.iloc[z]).timestamp()),"value":float(values[z])} for z in (a,b)]
        return []
    return {"support":levels(piv_lo,lo),"resistance":levels(piv_hi,hi),
            "lta":trend(piv_lo,lo,True),"ltb":trend(piv_hi,hi,False)}


# Separate observation cadence from REST traffic: the asynchronous worker
# still requests once per candle/minute, with one bounded opening retry.
BIQUOTE_MONITOR_SECONDS=2
ENTRY_WINDOW_SECONDS=10

def timely_signal(target, now, observed_opening, seconds=ENTRY_WINDOW_SECONDS):
    """Accept a real target bar only within the opening window."""
    return (observed_opening is not None and observed_opening==target
            and 0 <= (now-target).total_seconds() <= seconds)

def registered_signal_markers(history, source, symbol, minutes, bar_times):
    """Timely alerts in color; observed late readings in gray, never backfilled."""
    marks=[]
    for key, record in history.items():
        if key[:3]!=(source,symbol,minutes) or len(key)!=4: continue
        target=key[3]
        entry=record.get("Aviso de abertura UTC")
        observed=record.get("Leitura observada UTC",entry)
        direction=record.get("Leitura")
        if not valid_record(record): continue
        if direction not in ("CALL","PUT") or observed is None: continue
        if not target<=observed<target+pd.Timedelta(minutes=minutes): continue
        timely=entry is not None and timely_signal(target,entry,target)
        stamp=int(pd.Timestamp(target).timestamp())
        if stamp not in bar_times: continue
        marks.append({"time":stamp,"position":"belowBar" if direction=="CALL" else "aboveBar",
                      "color":("#00e69b" if direction=="CALL" else "#ff5964") if timely else "#9e91b0",
                      "shape":"arrowUp" if direction=="CALL" else "arrowDown",
                      "text":(direction+" · FORTE" if record.get("Força")=="Forte" else direction) if timely else direction+" · leitura"})
        # Only confirmed opening alerts get a final outcome; gray readings are not entries.
        # monitor_observe records the result only after the exact target candle closes.
        result=record.get("Avaliação")
        if timely and result in ("Acerto","Erro"):
            win=result=="Acerto"
            marks.append({"time":stamp,"position":"aboveBar" if direction=="CALL" else "belowBar",
                          "color":"#00e69b" if win else "#ff5964",
                          "shape":"circle" if win else "square","size":0.5,
                          "text":"✓ WIN" if win else "✕ LOSS"})
    return sorted(marks,key=lambda m:m["time"])


def vera_component(directory,name):
    import streamlit.components.v1 as components
    from pathlib import Path
    return components.declare_component(name,path=str(Path(__file__).resolve().parent/directory))


def chart_payload(d, symbol, minutes, forming=None, source=None, signal_history=None, overlays=False, auto=True, forming_time=None):
    bars=pd.concat([d.tail(300),forming] if forming is not None and not forming.empty else [d.tail(300)],ignore_index=True)
    if "datetime" not in bars.columns: return None
    bars=bars.dropna(subset=["datetime","open","high","low","close"]).sort_values("datetime").drop_duplicates("datetime",keep="last")
    data=[{"time":int(pd.Timestamp(r.datetime).timestamp()),"open":float(r.open),"high":float(r.high),"low":float(r.low),"close":float(r.close)} for r in bars.itertuples()]
    if not data: return None
    markers=registered_signal_markers(signal_history or {},source,symbol,minutes,{bar['time'] for bar in data})
    indicator_lines=[]
    if overlays:
        for name,color in [("EMA 9","#53bdfa"),("EMA 21","#edc45c"),("Banda superior","#907ba5"),("Banda inferior","#907ba5")]:
            if name not in d.columns: continue
            points=[{"time":int(pd.Timestamp(row["datetime"]).timestamp()),"value":float(row[name])}
                    for _,row in d.tail(300).iterrows()
                    if pd.notna(row[name]) and math.isfinite(float(row[name]))]
            if points:
                indicator_lines.append({"name":name,"color":color,"data":points})
    # A stable component key keeps the browser chart mounted while its
    # arguments (actual price data, indicators, and outcome markers) change.
    confirmed=int(pd.Timestamp(d.datetime.iloc[-1]).timestamp())
    form_ms=int(pd.Timestamp(forming_time).timestamp()*1000) if forming_time is not None and not pd.isna(forming_time) else 0
    payload=dict(data=data,markers=markers,indicators=indicator_lines,confirmed=confirmed,
           partial_at=form_ms,biquote=bool(auto and source=="biquote"),
           kraken=bool(auto and source=="Kraken" and symbol in KRAKEN),
           symbol=symbol,minutes=int(minutes),label=symbol[:30]+" · M"+str(minutes)+" · Fonte externa",
           auto=bool(auto))
    return payload


def publish_chart_snapshot(channel,payload):
    # Trusted, serialized data only; never interpolate raw markup or code.
    # The parent sends directly to the one persistent chart iframe. This also
    # works when a browser blocks BroadcastChannel or skips a hidden iframe.
    packet=json.dumps({"type":"vera:chartSnapshot","channel":channel,
                       "sent":int(time.time()*1000),"payload":payload},ensure_ascii=True,allow_nan=False)
    packet=packet.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    st.html("""<script>
(() => {
  const packet=PACKET;
  window.__veraChartPending=packet;
  function deliver(){
    if(window.__veraChartPending!==packet)return;
    const frame=document.querySelector('iframe[title$=".vera_live_chart"]');
    if(!frame||!frame.contentWindow)return;
    try{frame.contentWindow.postMessage(packet,new URL(frame.src,location.href).origin)}catch(e){}
  }
  deliver();setTimeout(deliver,200);setTimeout(deliver,700);setTimeout(deliver,1400);
})();
</script>""".replace("PACKET",packet,1),unsafe_allow_javascript=True)


def broker_chart(d, symbol, minutes, forming=None, source=None, signal_history=None, overlays=False, auto=True, forming_time=None, bridge_channel=None):
    payload=chart_payload(d,symbol,minutes,forming,source,signal_history,overlays,auto,forming_time)
    if payload is None: return False
    if bridge_channel:
        publish_chart_snapshot(bridge_channel,payload)
    else:
        vera_component("vera_chart","vera_live_chart")(**payload,default=None,
                       key=f"vera_chart_{source}_{symbol}_{minutes}_{auto}")
    return True

def detail(d,symbol, minutes, active=True, historic=False, compact=False, live_direction=None,target_zone=None, simple=False, forming=None, closing_at=None, chart_key=None, overlays=True, forming_sampled=False, source=None, signal_history=None, auto=True, forming_time=None, bridge_channel=None, draw_chart=True):
    a=d.iloc[-1]
    label,score,votes,confirmation=assessment(d,minutes,with_confirmation=True)
    label=label if active or historic else "AGUARDAR • DADOS ANTIGOS"
    if live_direction is not None: label=LABELS[live_direction]
    if not compact and not simple:
        col1,col2,col3,col4=st.columns(4)
        col1.metric("Último fechamento",f"{a.close:.6g}")
        col2.metric("RSI 14",f"{a['RSI 14']:.1f}")
        col3.metric("EMA 9",f"{a['EMA 9']:.6g}")
        col4.metric("EMA 21",f"{a['EMA 21']:.6g}")
    with st.container(border=True):
        if not simple:
            st.subheader(symbol+" · "+str(minutes)+" min")
            if "ALTA" in label.upper(): st.success(label)
            elif "BAIXA" in label.upper(): st.error(label)
            else: st.warning(label)
            st.caption(f"Confluência técnica: {score:+d}/{TOTAL_CONFLUENCES}. Não é probabilidade de acerto nem previsão validada." if active or historic else "Leitura atual indisponível: dados antigos.")
        if compact and not simple:
            col1,col2=st.columns(2)
            col1.metric("Último fechamento",f"{a.close:.6g}")
            col2.metric("RSI 14",f"{a['RSI 14']:.1f}")
        def draw_analysis_chart():
            if not (simple and broker_chart(d,symbol,minutes,forming=forming,source=source,signal_history=signal_history,overlays=overlays,auto=auto,forming_time=forming_time,bridge_channel=bridge_channel)):
                chart(d.tail(120),symbol,compact=compact,target_zone=target_zone,forming=forming,
                      minutes=minutes,terminal=simple,overlays=overlays,closing_at=closing_at,chart_key=chart_key,forming_sampled=forming_sampled)
        if draw_chart:
            draw_analysis_chart()
        if simple:
            st.caption("Sinais somente a favor da tendência EMA 21/50 e com padrão de candle fechado. Rompimentos próximos de LTA/LTB são bloqueados. Cruzamento isolado exige 4/7; rompimento + cruzamento: FORTE. Após cada sinal, espera uma vela fechada sem condição de entrada e uma nova confirmação, por ativo, fonte e período. ✓ WIN / ✕ LOSS: resultado técnico da vela fechada dos avisos de abertura. Setas cinza: leituras tardias, sem aviso de entrada.")
            st.caption("Transmissão não mede o atraso da corretora. Indicadores usam velas fechadas da consulta; não há garantia de entrada ou execução. Opções binárias têm alto risco.")
        if target_zone is not None: st.caption("Área colorida: intervalo da vela-alvo. A vela em formação, quando disponível, usa dados recebidos da fonte.")
        with st.expander("Indicadores e detalhes técnicos"):
            if simple:
                col1,col2,col3,col4=st.columns(4)
                col1.metric("Último fechamento",f"{a.close:.6g}")
                col2.metric("RSI 14",f"{a['RSI 14']:.1f}")
                col3.metric("EMA 9",f"{a['EMA 9']:.6g}")
                col4.metric("EMA 21",f"{a['EMA 21']:.6g}")
                st.caption(f"Confluência: {score:+d}/{TOTAL_CONFLUENCES}. Não é probabilidade de acerto.")
            st.caption("Tendência: "+confirmation["Tendência"]+" · Candle: "+confirmation["Padrão de candle"])
            for name,v in votes.items(): st.write(f"{name}: "+("alta" if v>0 else "baixa" if v<0 else "sem confirmação"))
            st.dataframe(d.tail(20),width="stretch")
        if historic:
            h,n=historical_check(d,minutes)
            st.caption(f"Verificação ilustrativa (gatilhos confirmados e uma vela de intervalo): {h}/{n} leituras coincidiram com a direção da vela seguinte (empates e lacunas de horário excluídos quando há datas). Não é validação fora da amostra." if n else "Nenhum sinal avaliável com os filtros atuais nesta amostra.")
            st.download_button("Baixar indicadores CSV",d.to_csv(index=False).encode("utf-8"),"analise_vera_ia.csv","text/csv")

def fetch_public_snapshot(source, symbol, minutes):
    """Worker only: no Streamlit calls, credentials or private session data."""
    requested_at=pd.Timestamp.now(tz="UTC")
    try:
        raw=market_snapshot(fetch_market(symbol,minutes,source),minutes,requested_at,last_is_forming=True)
        return raw,indicators(raw["closed"]),None
    except ValueError as exc:
        return None,None,str(exc)
    except Exception:
        return None,None,"Fonte temporariamente indisponível."


@st.cache_resource(show_spinner=False)
def public_market_pool():
    # Bound network concurrency across sessions. A slow asset never blocks
    # chart rendering or the confirmation of another asset's opening candle.
    return ThreadPoolExecutor(max_workers=6,thread_name_prefix="vera-public")


def refresh_public_snapshot(snapshot, signature, symbols, source, minutes, now, auto, manual,
                            preferred, last_raw, pool):
    """Schedule/collect independent requests without waiting on their futures."""
    same=bool(snapshot and snapshot["signature"]==signature and "public_jobs" in snapshot)
    if not same:
        if snapshot:
            for job in snapshot.get("public_jobs",{}).values(): job.cancel()
        entries={}
        calculations={}
        for symbol in symbols:
            raw=last_raw.get((source,symbol,minutes))
            if raw is not None:
                try: calculations[symbol]=(indicators(raw["closed"]),None)
                except ValueError as exc: calculations[symbol]=(None,str(exc))
            entries[symbol]=(symbol,raw,None,"Carregando cotação")
        snapshot={"signature":signature,"checked_at":now,"entries":entries,
                  "calculations":calculations,"public_jobs":{},"attempts":{}}
    jobs=snapshot["public_jobs"]
    entries=snapshot["entries"]
    calculations=snapshot["calculations"]
    attempts=snapshot["attempts"]
    def collect_completed():
        for symbol,job in list(jobs.items()):
            if not job.done(): continue
            del jobs[symbol]
            try: raw,d,error=job.result()
            except Exception: raw,d,error=None,None,"Fonte temporariamente indisponível."
            if raw is not None and d is not None and not error:
                last_raw[(source,symbol,minutes)]=raw
                if len(last_raw)>120: del last_raw[next(iter(last_raw))]
                entries[symbol]=(symbol,raw,None,None)
                calculations[symbol]=(d,None)
            else:
                previous=entries[symbol][1]
                # Retain the last actual chart on error, but disable new alerts.
                entries[symbol]=(symbol,previous,None,error or "Fonte indisponível") if previous is not None else (symbol,None,error or "Fonte indisponível",None)
    collect_completed()
    bucket=now.floor(f"{minutes}min")
    seconds=(now-bucket).total_seconds()
    ordered=sorted(symbols,key=lambda symbol:symbol!=preferred)
    for symbol in ordered:
        if symbol in jobs: continue
        last=attempts.get(symbol)
        raw=entries[symbol][1]
        current=(raw is not None and not raw["closed"].empty and raw["closed"].datetime.iloc[-1]+pd.Timedelta(minutes=minutes)==bucket)
        has_forming=raw is not None and forming_candle(raw["forming"],minutes,raw["observed_at"],now) is not None
        due=last is None or manual
        retry=False
        if auto and last is not None:
            age=(now-last["at"]).total_seconds()
            new_bucket=last["bucket"]!=bucket
            failed=entries[symbol][2] is not None or entries[symbol][3] is not None
            # A single extra request if the first opening snapshot arrived
            # before the provider finalized/published the new candle.
            retry=(not new_bucket and not last["retry"] and 3<=seconds<=8 and age>=3
                   and (not current or not has_forming))
            due=due or new_bucket or age>=60 or (failed and age>=20) or retry
        if due:
            jobs[symbol]=pool.submit(fetch_public_snapshot,source,symbol,minutes)
            attempts[symbol]={"at":now,"bucket":bucket,"retry":retry or bool(last and last["bucket"]==bucket and last["retry"])}
    if not auto and jobs:
        # Manual mode has no scheduled fragment to collect futures. Allow a
        # bounded wait for the selected asset/other jobs, then collect once.
        wait(tuple(jobs.values()),timeout=14)
        collect_completed()
    snapshot["fetched"]=[entries[symbol] for symbol in symbols]
    snapshot["checked_at"]=now
    return snapshot


@st.cache_data(ttl=12,max_entries=60,show_spinner=False)
def kraken_cached(symbol,minutes,bar_bucket=None):
    requested_at=pd.Timestamp.now(tz="UTC")
    try: return market_snapshot(fetch_market(symbol,minutes,"Kraken"),minutes,requested_at,last_is_forming=True),None
    except ValueError as e: return None,str(e)

@st.cache_data(ttl=25,max_entries=150,show_spinner=False)
def biquote_cached(symbol,minutes,bar_bucket=None):
    requested_at=pd.Timestamp.now(tz="UTC")
    try:
        data=fetch_market(symbol,minutes,"biquote")
        return market_snapshot(data,minutes,requested_at,last_is_forming=True),None
    except ValueError as exc:
        return None,str(exc)

@st.cache_resource(show_spinner=False)
def twelve_budget():
    return RequestBudget()

@st.cache_data(ttl=55,max_entries=120,show_spinner=False)
def twelve_cached(symbol,minutes,key):
    budget=twelve_budget()
    budget.reserve()
    requested_at=pd.Timestamp.now(tz="UTC")
    try: return market_snapshot(fetch_market(symbol,minutes,"Twelve Data",key),minutes,requested_at),None
    except ProviderRateLimit:
        budget.pause()
        raise LocalQuotaWait("Limite informado pela fonte; consultas pausadas por alguns minutos.") from None
    except ValueError as e: return None,str(e)

@st.cache_data(ttl=285,max_entries=120,show_spinner=False)
def twelve_slow_cached(symbol,minutes,key):
    return twelve_cached(symbol,minutes,key)

@st.cache_data(ttl=55,max_entries=60,show_spinner=False)
def quote_cached(symbol,minutes,key):
    budget=twelve_budget()
    budget.reserve()
    requested_at=pd.Timestamp.now(tz="UTC")
    try: return fetch_twelve_quote(symbol,minutes,key,requested_at),requested_at,None
    except ProviderRateLimit:
        budget.pause()
        raise LocalQuotaWait("Limite de consultas de cotação atingido.") from None
    except ValueError:
        return None,requested_at,"Cotação em formação indisponível."

@st.cache_resource(show_spinner=False)
def live_feed(source,key=""):
    return LiveFeed(source,key)

@st.cache_data(ttl=3600,max_entries=8,show_spinner=False)
def forex_catalog_cached(key):
    budget=twelve_budget()
    budget.reserve()
    try:
        return fetch_forex_catalog(key), None
    except ProviderRateLimit:
        budget.pause()
        raise LocalQuotaWait("Limite informado pela fonte; catálogo temporariamente indisponível.") from None
    except ValueError as exc:
        # Short-lived fallback avoids repeatedly hitting a failing API.
        return [{"symbol": p, "group": "Não confirmado", "base": "", "quote": ""} for p in CATALOG["Forex"]], str(exc)

def apply_chart_selection(state, selection_key, pending_key, symbols):
    """Consume a chart request only before the sidebar widget is instantiated."""
    requested=state.pop(pending_key,None)
    if requested in symbols:
        state[selection_key]=requested
    elif symbols and state.get(selection_key) not in symbols:
        state[selection_key]=symbols[0]

def other_active_alerts(opportunities, details, selected, opening_signals, minutes, now):
    """Show only other assets with a confirmed, unexpired opening signal."""
    visible=[]
    for row in opportunities:
        asset=row["Ativo"]
        if asset==selected or asset not in details: continue
        _,active,direction,expiry=details[asset]
        if not active or direction not in ("CALL","PUT") or expiry is None or now>=expiry: continue
        target=expiry-pd.Timedelta(minutes=minutes)
        recorded=opening_signals.get(asset)
        if recorded is None or recorded>now or not timely_signal(target,recorded,target): continue
        at_opening=timely_signal(target,now,target)
        label=("COMPRA AGORA" if direction=="CALL" else "VENDA AGORA") if at_opening else ("CALL · registrado" if direction=="CALL" else "PUT · registrado")
        visible.append((asset,row,direction,label))
    return visible

def portable_signal_payload(details, opening_signals, source, minutes, now, auto):
    """Minimal read-only session data; no user identifiers, credentials or orders."""
    signals=[]
    for symbol,recorded in opening_signals.items():
        if symbol not in details: continue
        _,active,direction,expiry=details[symbol]
        if not active or direction not in ("CALL","PUT") or expiry is None: continue
        target=expiry-pd.Timedelta(minutes=minutes)
        if recorded is None or recorded>now or not target<=now<expiry: continue
        if not timely_signal(target,recorded,target): continue
        signals.append({"asset":symbol,"source":source,"minutes":minutes,"direction":direction,
                        "target":int(target.timestamp()*1000),"issued":int(recorded.timestamp()*1000),
                        "expires":int(expiry.timestamp()*1000)})
    signals.sort(key=lambda item:item["issued"],reverse=True)
    return {"version":1,"generatedAt":int(now.timestamp()*1000),"automatic":bool(auto),
            "signals":signals[:MAX_WATCHLIST]}

def emit_portable_signals(details,opening_signals,source,minutes,auto):
    # Only the local Chrome extension reads this inert marker from the
    # authorized monitor page. It is absent when the opt-in is disabled.
    payload=portable_signal_payload(details,opening_signals,source,minutes,pd.Timestamp.now(tz="UTC"),auto)
    encoded=html_escape(json.dumps(payload,ensure_ascii=False,separators=(",",":")))
    st.markdown(f'<div id="vera-portable-v1" style="display:none" aria-hidden="true">{encoded}</div>',unsafe_allow_html=True)

def queue_chart_selection(pending_key, symbol):
    # Notification buttons belong to a fragment; do not mutate a widget
    # owned by the full application from that fragment's callback.
    st.session_state[pending_key]=symbol

def dashboard_tiles(admin, market_allowed):
    if not admin:
        return [
            ("lab","◇","Laboratório de velas","Explore corpo, pavios e indicadores em gráficos sintéticos.","Abrir laboratório","Laboratório de velas",True,"violet"),
            ("csv","▤","Análise de histórico","Importe velas históricas autorizadas e examine indicadores.","Analisar CSV","Análise CSV",True,"violet"),
            ("method","?","Guia de estudo","Conceitos de análise gráfica e limites dos indicadores.","Consultar guia","Metodologia",True,"violet"),
        ]
    tiles=[
        ("market","↗","Mercado ao vivo","Acompanhe velas, sinais técnicos e os ativos selecionados.","Abrir monitor" if market_allowed else "Cotações restritas","Monitor de mercado",market_allowed,"ruby"),
        ("replay","◇","Simulador","Pratique a leitura de velas com pontos fictícios.","Iniciar treino","Simulador de opções binárias",True,"violet"),
        ("lab","◇","Laboratório de velas","Confira o espaço de estudo da Academy.","Abrir laboratório","Laboratório de velas",True,"violet"),
        ("csv","▤","Análise de histórico","Importe suas próprias velas em CSV e examine os indicadores.","Analisar CSV","Análise CSV",True,"violet"),
        ("method","?","Metodologia","Conheça os critérios técnicos, a origem dos dados e os limites dos sinais.","Consultar método","Metodologia",True,"violet"),
    ]
    if admin:
        tiles.append(("users","♙","Administração","Consulte os cadastros e gerencie as permissões de acesso.","Gerenciar usuários","Administração",True,"ruby"))
    return tiles

if page=="Visão geral":
    with st.container(key="vera_dashboard"):
        intro="Abra o mercado ao vivo, acompanhe seus ativos ou pratique com o simulador." if is_admin else "Explore exercícios didáticos, gráficos históricos e indicadores, sem dinheiro real."
        st.markdown(f'<section class="vera-home-banner"><div><h1>{"Visão geral" if is_admin else "V.E.R.A IA Academy"}</h1><p>{intro}</p></div><div class="vera-home-mark" aria-hidden="true">◆</div></section>',unsafe_allow_html=True)
        previous_snapshot=st.session_state.get("monitor_snapshot") or {}
        previous_signature=previous_snapshot.get("signature") or ()
        previous_source=previous_signature[0] if len(previous_signature)>=3 else "—"
        previous_assets=len(previous_signature[2]) if len(previous_signature)>=3 else 0
        history_count=len(st.session_state.get("monitor_history",{}))
        if is_admin:
            first,second,third=st.columns(3,gap="medium")
            first.metric("Ativos na última seleção",previous_assets if previous_signature else "—")
            second.metric("Leituras registradas",history_count)
            third.metric("Última fonte utilizada",previous_source)
        st.markdown('<div class="vera-home-section"><h2>Acessos rápidos</h2></div>',unsafe_allow_html=True)
        tiles=dashboard_tiles(is_admin,is_admin or SHARE_TWELVE or SHARE_KRAKEN)
        for offset in range(0,len(tiles),3):
            cols=st.columns(3,gap="medium")
            for col,(slug,mark,title,description,button,target,enabled,style) in zip(cols,tiles[offset:offset+3]):
                with col:
                    with st.container(border=True,key="vera_tile_"+slug):
                        st.markdown(f'<div class="vera-tile {style}"><span class="vera-tile-icon" aria-hidden="true">{mark}</span><h3>{title}</h3><p>{description}</p></div>',unsafe_allow_html=True)
                        st.button(button,key="vera_go_"+slug,width="stretch",type="primary" if slug=="market" else "secondary",disabled=not enabled,on_click=open_vera_page,args=(target,))
        if not is_admin:
            st.caption("A Academy não oferece cotações ao vivo, sinais de entrada, ordens ou recomendações de investimento.")
elif page=="Monitor de mercado" and is_admin:
    st.markdown("### Mercado ao vivo")
    allowed_sources=[]
    if is_admin or SHARE_KRAKEN: allowed_sources.append("Kraken")
    if is_admin or SHARE_TWELVE: allowed_sources.extend(["Twelve Data","biquote"])
    if not allowed_sources:
        st.info("As cotações estão reservadas ao administrador até obter autorização de exibição a terceiros. Você pode usar Treinar (demo) ou Importar histórico no menu.")
        st.stop()
    def compatible_sources(category):
        names={"Criptomoedas":["Kraken","Twelve Data"],"Forex":["biquote","Twelve Data"]}
        return [name for name in names.get(category,["Twelve Data"]) if name in allowed_sources]

    markets=[name for name in CATALOG if compatible_sources(name)]
    # All controls share the sidebar. Expanders keep the chart area clear.
    with st.sidebar.expander("🌐 Mercado e período",expanded=False):
        market_default=monitor_pref("simple_market","Criptomoedas")
        if market_default not in markets: market_default=markets[0]
        if st.session_state.get("simple_market") not in markets: st.session_state.pop("simple_market",None)
        category=st.selectbox("Mercado",markets,index=None if "simple_market" in st.session_state else markets.index(market_default),key="simple_market",on_change=remember_monitor_settings)
        period_options=list(INTERVALS)
        period_default=monitor_pref("monitor_period","5 minutos")
        if period_default not in period_options: period_default=period_options[1]
        if st.session_state.get("monitor_period") not in period_options: st.session_state.pop("monitor_period",None)
        period=st.selectbox("Tempo da vela",period_options,index=None if "monitor_period" in st.session_state else period_options.index(period_default),key="monitor_period",on_change=remember_monitor_settings)
    minutes=INTERVALS[period]
    assets_slot=st.sidebar.expander("📌 Ativos e gráfico",expanded=True)
    with st.sidebar.expander("⚙️ Configurações e áudio",expanded=False):
        auto=st.toggle("Atualizar automaticamente",value=bool(monitor_pref("monitor_auto_v41",True)),key="monitor_auto_v41",on_change=remember_monitor_settings,help="Desligue para pausar os preços e a análise automática. Use Atualizar análise para uma consulta manual.")
        compact=False
        choices=compatible_sources(category)
        source_key="monitor_source_"+category
        if st.session_state.get(source_key) not in choices:
            previous=monitor_pref(source_key,st.session_state.get("monitor_source") if category=="Criptomoedas" else None)
            st.session_state[source_key]=previous if previous in choices else choices[0]
        source=st.selectbox("Fonte de cotações",choices,index=None,key=source_key,on_change=remember_monitor_settings,disabled=len(choices)==1)
        audio=st.checkbox("🔊 Alertas sonoros automáticos (CALL e PUT)",value=bool(monitor_pref("monitor_sound",True)),key="monitor_sound",on_change=remember_monitor_settings)
        st.caption("O navegador pode exigir um clique na página para reproduzir o som.")
        portable=st.toggle("🤖 Robô flutuante",value=bool(monitor_pref("vera_portable_enabled",False)),key="vera_portable_enabled",on_change=remember_monitor_settings,help="Autoriza a extensão local da V.E.R.A IA a ler somente os sinais confirmados desta página. Mantenha o monitor aberto.")
        extra=""
        if source in ("Twelve Data","biquote"):
            extra_key="extra_symbol_"+source+"_"+category
            extra=st.text_input("Adicionar símbolo não listado (opcional)",value=str(monitor_pref(extra_key,"")),placeholder="Ex.: GBP/CHF" if source=="biquote" else "Ex.: GBP/CHF ou IBM",key=extra_key,on_change=remember_monitor_settings).strip().upper()
        if source=="Twelve Data":
            st.caption("Limite de consultas compartilhado: até 6/min e 720/24 h. A cobertura e o atraso dependem do plano.")
        elif source=="biquote":
            st.caption("biquote: Forex sem chave; velas via REST e preços por transmissão quando disponível. Cobertura depende da fonte.")
        else:
            st.caption("Kraken: histórico por consulta e atualização contínua de preços quando disponível. Sem chave.")
        st.markdown("**Usar ao lado da corretora**")
        st.caption("Abra cada página em uma janela própria. No Windows, use Win + ← e Win + → para dividir a tela. Recolha o menu lateral se precisar. O app não acessa contas nem executa ordens.")
        if source=="Twelve Data" and category=="Forex":
            show_catalog=st.checkbox("Ver lista completa de paridades",value=bool(monitor_pref("catalog_show",False)),key="catalog_show",on_change=remember_monitor_settings)
        else:
            show_catalog=False
        catalog_slot=st.container()
    if source=="Twelve Data" and not DATA_KEY:
        remember_monitor_settings()
        st.info("A fonte de cotações precisa da configuração TWELVE_DATA_API_KEY nos Secrets do Streamlit. Escolha criptomoedas na Kraken se disponível.")
        st.stop()
    opts=list(CATALOG[category])
    if source=="Twelve Data" and category=="Forex":
        with st.spinner("Carregando pares de moedas..."):
            try:
                catalog,catalog_error=forex_catalog_cached(DATA_KEY)
            except LocalQuotaWait as exc:
                catalog=st.session_state.get("last_forex_catalog") or [{"symbol":p,"group":"Não confirmado","base":"","quote":""} for p in CATALOG["Forex"]]
                catalog_error=str(exc)
            else:
                if not catalog_error: st.session_state.last_forex_catalog=catalog
        opts=[item["symbol"] for item in catalog]
        with catalog_slot:
            st.caption(f"{len(opts)} pares no catálogo"+(" de reserva; cobertura não confirmada." if catalog_error else " da Twelve Data; disponibilidade depende do plano."))
            if show_catalog:
                groups={"Major":"Principal","Minor":"Cruzado / secundário","Exotic":"Exótico"}
                st.dataframe(pd.DataFrame([{"Par":item["symbol"],"Grupo":groups.get(item["group"],item["group"]),"Moeda base":item["base"],"Moeda cotada":item["quote"]} for item in catalog]),hide_index=True,width="stretch",height=400)
    if extra:
        if re.fullmatch(r"[A-Z]{2,8}/[A-Z]{2,8}" if source=="biquote" else r"[A-Z0-9./:_-]{1,30}",extra):
            if extra not in opts: opts.append(extra)
        else:
            with catalog_slot: st.warning("Símbolo inválido.")
    opts=list(dict.fromkeys(opts))
    defaults=opts[:1] if category=="Forex" else opts[:2]
    selection_key="selection_"+source+"_"+category
    chart_selection_key="detail_"+source+"_"+category
    chart_pending_key="pending_"+chart_selection_key
    defaults=[symbol for symbol in monitor_pref(selection_key,defaults) if symbol in opts][:MAX_WATCHLIST]
    with assets_slot:
        if selection_key in st.session_state:
            valid=[symbol for symbol in st.session_state[selection_key] if symbol in opts][:MAX_WATCHLIST]
            if valid!=st.session_state[selection_key]: st.session_state[selection_key]=valid
        symbols=st.multiselect("Ativos a acompanhar",opts,default=defaults if selection_key not in st.session_state else None,max_selections=MAX_WATCHLIST,key=selection_key,on_change=remember_monitor_settings,placeholder="Digite o nome ou símbolo")
        st.caption(f"{len(symbols)} de até {min(MAX_WATCHLIST,len(opts))} ativos selecionados.")
        if chart_selection_key not in st.session_state and monitor_pref(chart_selection_key,None) in symbols:
            st.session_state[chart_selection_key]=monitor_pref(chart_selection_key,None)
        apply_chart_selection(st.session_state,chart_selection_key,chart_pending_key,symbols)
        if symbols:
            st.selectbox("Ativo exibido no gráfico",symbols,index=None,key=chart_selection_key,on_change=remember_monitor_settings,disabled=len(symbols)==1)
        overlays=st.toggle("Indicadores no gráfico",value=bool(monitor_pref("chart_overlays",False)),key="chart_overlays",on_change=remember_monitor_settings,help="Exibe médias e bandas calculadas com velas fechadas.")
    remember_monitor_settings()
    if not symbols:
        st.info("Escolha pelo menos um ativo no menu lateral para analisar.")
        st.stop()
    streaming_allowed=auto and (source in ("Kraken","biquote") or any(s in TWELVE_TRIAL for s in symbols))
    # BiQuote uses a permanent browser chart and direct snapshot delivery.
    # The 2-second fragment no longer owns or redraws the chart element.
    stable_chart=bool(auto and source=="biquote")
    chart_channel=None
    if stable_chart:
        chart_symbol=st.session_state.get(chart_selection_key)
        if chart_symbol not in symbols: chart_symbol=symbols[0]
        identity=(str(user.id),source,chart_symbol,minutes)
        channel_record=st.session_state.get("vera_chart_channel")
        if not channel_record or channel_record["identity"]!=identity:
            channel_record={"identity":identity,"channel":secrets.token_urlsafe(24)}
            st.session_state.vera_chart_channel=channel_record
        chart_channel=channel_record["channel"]
        # Initial data are sent with the chart itself; it need not wait for
        # the fast signal fragment or a message from a hidden component.
        last_raw=st.session_state.setdefault("monitor_last_raw",{})
        seed_key=(source,chart_symbol,minutes)
        seed_raw=last_raw.get(seed_key)
        if seed_raw is None:
            try:
                seed_raw,_=biquote_cached(chart_symbol,minutes,pd.Timestamp.now(tz="UTC").floor(f"{minutes}min").isoformat())
            except Exception:
                seed_raw=None
            if seed_raw is not None:
                last_raw[seed_key]=seed_raw
                if len(last_raw)>120: del last_raw[next(iter(last_raw))]
        seed_payload=None
        if seed_raw is not None and not seed_raw["closed"].empty:
            seed_d=seed_raw["closed"]
            if overlays:
                try: seed_d=indicators(seed_d)
                except ValueError: pass
            seed_partial=forming_candle(seed_raw["forming"],minutes,seed_raw["observed_at"],pd.Timestamp.now(tz="UTC"))
            seed_payload=chart_payload(seed_d,chart_symbol,minutes,forming=seed_partial,source=source,
                signal_history=st.session_state.get("monitor_history",{}),overlays=overlays,auto=True,forming_time=seed_raw["observed_at"])
        monitor_header=st.container(height=300,border=False)
        graph_host=st.container()
        chart_column,side_column=graph_host.columns([5.5,1.1],gap="small",vertical_alignment="top")
        with chart_column:
            with st.container(border=True):
                vera_component("vera_chart","vera_live_chart")(mode="receive",channel=chart_channel,
                    symbol=chart_symbol,minutes=minutes,label=chart_symbol+" · M"+str(minutes)+" · Fonte externa",
                    seed=seed_payload,auto=True,default=None,key="vera_chart_static_"+chart_channel)
        side_host=side_column.empty()
        technical_host=st.container()
        table_host=st.container()
    @st.fragment(run_every=(None if not auto else BIQUOTE_MONITOR_SECONDS if source=="biquote" else 20 if source=="Kraken" else 30))
    def monitor():
        # Callbacks execute before a fragment rerun. Process a click before
        # fetching data or rebuilding alert widgets (which may expire).
        if chart_pending_key in st.session_state:
            st.rerun(scope="app")
        # Keep the prior bounded permission recheck interval even with faster chart repaint.
        auth_key=(str(user.id),source)
        auth_record=st.session_state.get("stream_auth_v43")
        tick_clock=time.monotonic()
        if not auth_record or auth_record["key"]!=auth_key or tick_clock-auth_record["at"]>=10:
            current=get_verified_user()
            auth_status=check_access(current)
            auth_record={"key":auth_key,"at":tick_clock,"status":auth_status}
            st.session_state.stream_auth_v43=auth_record
        else:
            auth_status=auth_record["status"]
        if auth_status not in ("admin","approved") or (auth_status!="admin" and not (SHARE_KRAKEN if source=="Kraken" else SHARE_TWELVE)):
            if stable_chart:
                publish_chart_snapshot(chart_channel,{"revoked":True})
                side_host.empty()
            st.error("Acesso ao monitor indisponível."); return
        source_status,refresh=st.columns([2.4,1],vertical_alignment="center")
        manual=refresh.button("Atualizar análise",type="primary",width="stretch")
        status_host=st.container()
        reading_host=st.container()
        chart_host=None if stable_chart else st.container()
        rows=[]
        details={}
        diagnostics={}
        if "monitor_history" not in st.session_state:
            st.session_state.monitor_history={}
        history=st.session_state.monitor_history
        changed=st.session_state.setdefault("vera_dirty_history",set())
        new_readings=[]
        opening_bars={}
        opening_signals={}
        waiting=0
        if "monitor_last_raw" not in st.session_state:
            st.session_state.monitor_last_raw={}
        last_raw=st.session_state.monitor_last_raw
        signature=(source,minutes,tuple(symbols),"v45")
        snapshot=st.session_state.get("monitor_snapshot")
        # Faster chart rendering must not increase REST requests or quota.
        cycle_now=pd.Timestamp.now(tz="UTC")
        bucket=cycle_now.floor(f"{minutes}min")
        new_selection=not snapshot or snapshot["signature"]!=signature
        due=bool(new_selection or manual)
        if auto and not new_selection:
            checked=snapshot["checked_at"]
            due=due or (cycle_now-checked).total_seconds()>=(60 if source in ("Kraken","biquote") else 60)
            if source in ("Kraken","biquote"):
                due=due or bucket!=checked.floor(f"{minutes}min")
            elif len(symbols)==1 and (cycle_now-checked).total_seconds()>=55:
                due=due or bucket!=checked.floor(f"{minutes}min")
        if source in ("Kraken","biquote"):
            snapshot=refresh_public_snapshot(snapshot,signature,symbols,source,minutes,cycle_now,auto,manual,st.session_state.get(chart_selection_key),last_raw,public_market_pool())
            st.session_state.monitor_snapshot=snapshot
        elif due:
            fetched=[]
            with (st.spinner("Consultando a fonte de mercado...") if manual or not auto else nullcontext()):
                for symbol in symbols:
                    queued=None
                    cache_key=(source,symbol,minutes)
                    try:
                        raw,err=(kraken_cached(symbol,minutes,bucket.isoformat()) if source=="Kraken" else biquote_cached(symbol,minutes,bucket.isoformat()) if source=="biquote" else (twelve_cached(symbol,minutes,DATA_KEY) if len(symbols)==1 else twelve_slow_cached(symbol,minutes,DATA_KEY)))
                    except LocalQuotaWait as exc:
                        queued=str(exc)
                        raw=last_raw.get(cache_key)
                        if not isinstance(raw,dict): raw=None
                        err=None
                    else:
                        if raw is None and err and cache_key in last_raw:
                            raw,queued,err=last_raw[cache_key],err,None
                        if raw is not None:
                            last_raw[cache_key]=raw
                            if len(last_raw)>120: del last_raw[next(iter(last_raw))]
                    fetched.append((symbol,raw,err,queued))
            # Compute indicators only on a newly fetched closed snapshot, not
            # on every chart tick. Raw, provisional prices remain separate.
            calculations={}
            for symbol,raw,err,queued in fetched:
                if raw is not None and not err:
                    try: calculations[symbol]=(indicators(raw["closed"]),None)
                    except ValueError as exc: calculations[symbol]=(None,str(exc))
            snapshot={"signature":signature,"fetched":fetched,"checked_at":cycle_now,"calculations":calculations}
            st.session_state.monitor_snapshot=snapshot
        quote_view=None
        if source=="Twelve Data":
            valid=[r for r in snapshot["fetched"] if r[1] is not None and not r[2] and not r[3]]
            preferred=st.session_state.get(chart_selection_key)
            candidate=next((r for r in valid if r[0]==preferred),valid[0] if valid else None)
            if candidate is not None:
                check_now=pd.Timestamp.now(tz="UTC")
                feed=candidate[1]
                observed=feed["observed_at"]
                bar=forming_candle(feed["forming"],minutes,observed,check_now)
                if bar is None or (check_now-observed).total_seconds()>=60:
                    qkey=(candidate[0],minutes)
                    saved=st.session_state.get("monitor_quote_v41")
                    if (auto and due) or manual or not saved or saved["key"]!=qkey:
                        try:
                            quote,qtime,qerror=quote_cached(candidate[0],minutes,DATA_KEY)
                        except LocalQuotaWait:
                            quote,qtime,qerror=None,None,"Cotação em formação na fila de atualização."
                        saved={"key":qkey,"quote":quote,"time":qtime,"error":qerror}
                        st.session_state.monitor_quote_v41=saved
                    quote_view=saved
        # Keep subscriptions warm before the opening boundary. Public REST
        # workers are independent and may complete on different refreshes.
        stream_views={}
        if auto and source!="biquote":
            feed_live=live_feed(source,DATA_KEY if source=="Twelve Data" else "")
            for symbol in symbols:
                stream_views[symbol]=feed_live.read(symbol,minutes)
        now=pd.Timestamp.now(tz="UTC")
        for symbol,raw,err,queued in snapshot["fetched"]:
            if queued: waiting+=1
            if raw is None or err:
                rows.append({"Ativo":symbol,"Dados":err or queued or "Sem dados","Leitura":"NA FILA" if queued else "AGUARDAR · INDISPONÍVEL","Leitura registrada (Brasília)":"—","Abertura da vela alvo (Brasília)":"—","Fim da vela alvo (Brasília)":"—","Atraso após abertura":"—","Última vela (Brasília)":"—","Confluência":"—","Ordem técnica":-1})
                continue
            try:
                closed=raw["closed"]  # immutable request-time closed set
                d,calculation_error=snapshot["calculations"][symbol]
                if calculation_error: raise ValueError(calculation_error)
                # A fast observation loop must not recalculate the same historical
                # setups whenever there is no newly retrieved candle data.
                setup_cache=snapshot.setdefault("setup_cache",{})
                cached_setup=setup_cache.get(symbol)
                if cached_setup is not None and cached_setup[0] is d:
                    _,technical_label,score,technical_votes,confirmation,neutral_closed,recent_setup=cached_setup
                else:
                    technical_label,score,technical_votes,confirmation,neutral_closed=assessment(d,minutes,with_confirmation=True,with_neutral=True)
                    # A late setup is history only, never a current opening alert.
                    recent_setup=None
                    if source=="biquote" and technical_label=="AGUARDAR" and len(d)>=60:
                        for offset in range(1,min(7,len(d)-54)):
                            past=d.iloc[:-offset]
                            if len(past)<54: break
                            past_label,past_score,past_votes=assessment(past,minutes)
                            if past_label!="AGUARDAR":
                                recent_setup=(past_score,past_votes,past.datetime.iloc[-1])
                                break
                    setup_cache[symbol]=(d,technical_label,score,technical_votes,confirmation,neutral_closed,recent_setup)
                diagnostics[symbol]=(technical_label,score,technical_votes,confirmation)
                last_start=d.datetime.iloc[-1]
                reading_now=pd.Timestamp.now(tz="UTC")
                direction,expiry=alert_direction(score,last_start,minutes,reading_now,queued=bool(queued),qualified=technical_label!="AGUARDAR")
                active=expiry is not None
                target=last_start+pd.Timedelta(minutes=minutes)
                stamp=target.tz_convert(BRASIL)
                created=monitor_observe(history,source,symbol,minutes,closed,score if direction!="AGUARDAR" else 0,reading_now,changed=changed,qualified=direction!="AGUARDAR",neutral_closed=neutral_closed)
                record=history.get((source,symbol,minutes,target))
                waiting_rearm=direction!="AGUARDAR" and record is None
                if created and record is not None:
                    record["Gatilho"]=trigger_description(technical_votes,direction)
                    record["Confluências possíveis"]=TOTAL_CONFLUENCES
                    record["Força"]="Forte" if strong_confluence(technical_votes,direction) else "Normal"
                    record.update(confirmation)
                # If the provider revises the candle, do not present a contradictory alert as the original reading.
                if record and direction!="AGUARDAR" and (direction!=record["Leitura"] or not valid_record(record)):
                    direction="AGUARDAR"
                timing=target_timing(target,expiry,record["Registro UTC"],reading_now) if direction!="AGUARDAR" and record else None
                if direction!="AGUARDAR" and not timing: direction="AGUARDAR"
                # Mark only a real target candle, using the same confirmed reading.
                if direction in ("CALL","PUT") and record and not queued:
                    if record.get("Leitura observada UTC") is None or (record.get("Aviso de abertura UTC") is None and 0 <= (reading_now-target).total_seconds() <= ENTRY_WINDOW_SECONDS):
                        candidate=forming_candle(raw["forming"],minutes,raw["observed_at"],reading_now)
                        if quote_view and quote_view["key"]==(symbol,minutes):
                            quoted=forming_candle(quote_view["quote"],minutes,quote_view["time"],reading_now)
                            if quoted is not None: candidate=quoted
                        if candidate is None and auto and source!="biquote":
                            streamed,_=stream_views.get(symbol,(None,"indisponível"))
                            if streamed is not None and streamed.opening==target:
                                candidate=streamed.frame()
                        actual_opening=candidate.datetime.iloc[-1] if candidate is not None else None
                        if actual_opening==target and target<=reading_now<expiry:
                            if record.get("Leitura observada UTC") is None:
                                changed.add((source,symbol,minutes,target))
                                record["Leitura observada UTC"]=reading_now
                                record["_observed_bar"]=candidate.iloc[-1][["datetime","open","high","low","close"]].to_dict()
                            if record.get("Aviso de abertura UTC") is None and timely_signal(target,reading_now,actual_opening):
                                opening_bars[symbol]=candidate
                                changed.add((source,symbol,minutes,target))
                                record["Aviso de abertura UTC"]=reading_now
                                record["_opening_bar"]=candidate.iloc[-1][["datetime","open","high","low","close"]].to_dict()
                                new_readings.append((symbol,direction))
                    if record.get("Aviso de abertura UTC") is not None:
                        opening_signals[symbol]=record["Aviso de abertura UTC"]
                # A browser-side biquote quote can be live while the provider's
                # server OHLC history is late. Explain the actual delay and
                # preserve confirmed technical bias without calling it an entry.
                technical_bias=None
                if technical_label!="AGUARDAR":
                    technical_bias="COMPRA" if score>0 else "VENDA"
                state="Dados recentes da fonte" if active else "Vela desatualizada / aguarde nova consulta"
                if not active and source=="biquote":
                    lag=max(0,int((reading_now-target).total_seconds()))
                    state=f"Histórico biquote atrasado ({lag} s); sem entrada validada"
                display_reading=LABELS[direction]
                if direction=="AGUARDAR" and not technical_bias and recent_setup:
                    past_score,past_votes,past_stamp=recent_setup
                    side="COMPRA" if past_score>0 else "VENDA"
                    trigger=trigger_description(past_votes,"CALL" if past_score>0 else "PUT")
                    display_reading=f"ÚLTIMO SINAL TÉCNICO: {side} · HISTÓRICO, NÃO ENTRAR AGORA"
                    if trigger:
                        display_reading+=f" · {trigger}"
                    state=f"Configuração confirmada na vela de {past_stamp.tz_convert(BRASIL).strftime('%H:%M')} (histórico)"
                if direction=="AGUARDAR" and technical_bias:
                    # A confirmed closed-candle setup remains visible even when
                    # the provider missed the narrow next-candle entry window.
                    # Never mislabel a late setup as an executable NOW alert.
                    trigger=trigger_description(technical_votes,"CALL" if score>0 else "PUT")
                    display_reading=f"SINAL TÉCNICO DE {technical_bias} · SEM ENTRADA AGORA"
                    if trigger:
                        display_reading+=f" · {trigger}"
                if source=="biquote" and not active:
                    # Distinguish a delayed provider candle from a strategy that
                    # has no validated pattern. Do not create an entry from
                    # browser-only prices.
                    state += " · sinais aguardam OHLC fechado atualizado"
                elif source=="biquote" and active and technical_label=="AGUARDAR":
                    state="Cotação válida · sem confluência confirmada nesta vela"
                if queued: state="Aguardando atualização do fornecedor"
                elif waiting_rearm: state="Aguardando novas confluências"
                rows.append({"Ativo":symbol,"Ordem técnica":abs(score) if active else -1,"Dados":state,"Leitura":display_reading,"Leitura registrada (Brasília)":timing["recorded"] if timing else "—","Abertura da vela alvo (Brasília)":timing["opening"] if timing else "—","Fim da vela alvo (Brasília)":timing["closing"] if timing else "—","Atraso após abertura":timing["delay"] if timing else "—","Última vela (Brasília)":stamp.strftime("%d/%m %H:%M"),"Confluência":f"{score:+d}/{TOTAL_CONFLUENCES}" if active else "—"})
                details[symbol]=(d,active,direction,expiry)
            except ValueError as e:
                rows.append({"Ativo":symbol,"Dados":str(e),"Leitura":"AGUARDAR · INDISPONÍVEL","Leitura registrada (Brasília)":"—","Abertura da vela alvo (Brasília)":"—","Fim da vela alvo (Brasília)":"—","Atraso após abertura":"—","Última vela (Brasília)":"—","Confluência":"—","Ordem técnica":-1})
        # Recheck expiry after all assets are processed; suppress alerts that closed during the scan.
        now=pd.Timestamp.now(tz="UTC")
        for row in rows:
            asset=row["Ativo"]
            if asset in details:
                series,active,direction,expiry=details[asset]
                if expiry is not None and now>=expiry:
                    details[asset]=(series,False,"AGUARDAR",None)
                    row.update({"Leitura":"AGUARDAR","Dados":"Vela-alvo encerrada; aguarde nova consulta","Ordem técnica":-1,"Confluência":"—","Abertura da vela alvo (Brasília)":"—","Fim da vela alvo (Brasília)":"—","Leitura registrada (Brasília)":"—","Atraso após abertura":"—"})
        new_readings=[(asset,direction) for asset,direction in new_readings
                      if asset in details and details[asset][2]==direction
                      and timely_signal(details[asset][3]-pd.Timedelta(minutes=minutes),now,
                                        details[asset][3]-pd.Timedelta(minutes=minutes))]
        # A slow multi-asset scan must not publish a late opening alert.
        for asset in list(opening_signals):
            if asset in opening_bars and not any(a==asset for a,_ in new_readings):
                target=details[asset][0].datetime.iloc[-1]+pd.Timedelta(minutes=minutes)
                changed.add((source,asset,minutes,target))
                history[(source,asset,minutes,target)].pop("Aviso de abertura UTC",None)
                history[(source,asset,minutes,target)].pop("_opening_bar",None)
                opening_signals.pop(asset,None)
                opening_bars.pop(asset,None)
        cadence=(f"monitor a cada {BIQUOTE_MONITOR_SECONDS}s; histórico na virada / ~1 min; transmissão contínua" if source=="biquote" else "histórico na virada da vela / ~1 min; transmissão contínua") if source in ("Kraken","biquote") else ("histórico ~1 min" if len(symbols)==1 else "histórico ~5 min (lista)")
        source_status.caption(f"{source} · {'Atualização automática '+cadence if auto else 'Pausado · use Atualizar análise'} · Brasília")
        if auto and source=="Twelve Data":
            status_host.caption("Consultas automáticas consomem a cota gratuita. Desative quando não estiver acompanhando.")
        if waiting:
            status_host.info(f"{waiting} de {len(symbols)} ativos aguardam nova consulta. Não há alerta para ativos na fila.")
        if new_readings and audio:
            types={direc for _,direc in new_readings}
            status_host.audio(alert_wav(next(iter(types)) if len(types)==1 else "MIXED"),format="audio/wav",autoplay=True)
        ranking=pd.DataFrame(rows).sort_values("Ordem técnica",ascending=False).drop(columns="Ordem técnica")
        short={LABELS["CALL"]:"↑ ALTA (CALL)",LABELS["PUT"]:"↓ BAIXA (PUT)",LABELS["AGUARDAR"]:"AGUARDAR"}
        overview=ranking[["Ativo","Leitura","Fim da vela alvo (Brasília)","Dados"]].copy()
        overview["Leitura"]=overview["Leitura"].map(lambda value:short.get(value,value))
        overview=overview.rename(columns={"Fim da vela alvo (Brasília)":"Vela-alvo até","Dados":"Situação"})
        opportunities=[row for row in rows if row["Ativo"] in details
                       and details[row["Ativo"]][1]
                       and details[row["Ativo"]][2] in ("CALL","PUT")
                       and details[row["Ativo"]][3] is not None
                       and now<details[row["Ativo"]][3]]
        if portable:
            emit_portable_signals(details,opening_signals,source,minutes,auto)
        selected=chart_symbol if stable_chart else None
        if stable_chart and chart_symbol not in details:
            reading_host.info(f"{chart_symbol} · aguardando velas válidas da fonte. O gráfico permanece na seleção atual.")
        if details and (not stable_chart or chart_symbol in details):
            requested=chart_symbol if stable_chart else st.session_state.get(chart_selection_key,symbols[0])
            selected=requested if requested in details else next(iter(details))
            if selected!=requested:
                reading_host.warning(f"{requested} está sem dados válidos. Exibindo {selected} temporariamente; altere o ativo no menu lateral.")
            d,active,direction,expiry=details[selected]
            row=next(r for r in rows if r["Ativo"]==selected)
            # Reading and latest source price share one compact header.
            with reading_host.container(border=True):
                reading_slot,price_slot=st.columns([1.1,1])
                with reading_slot:
                    opening_alert=(active and direction in ("CALL","PUT") and expiry is not None
                                   and selected in opening_signals
                                   and timely_signal(expiry-pd.Timedelta(minutes=minutes),pd.Timestamp.now(tz="UTC"),expiry-pd.Timedelta(minutes=minutes)))
                    if opening_alert and direction=="CALL": st.success("↑ COMPRE AGORA · CALL")
                    elif opening_alert and direction=="PUT": st.error("↓ VENDA AGORA · PUT")
                    elif direction=="CALL": st.success(short[LABELS["CALL"]])
                    elif direction=="PUT": st.error(short[LABELS["PUT"]])
                    elif row["Leitura"].startswith(("VIÉS DE COMPRA","SINAL TÉCNICO DE COMPRA")): st.info("↑ VIÉS DE COMPRA · SEM ENTRADA")
                    elif row["Leitura"].startswith(("VIÉS DE VENDA","SINAL TÉCNICO DE VENDA")): st.info("↓ VIÉS DE VENDA · SEM ENTRADA")
                    elif row["Leitura"].startswith("ÚLTIMO SINAL TÉCNICO: COMPRA"): st.info("↑ ÚLTIMO SINAL: COMPRA · HISTÓRICO")
                    elif row["Leitura"].startswith("ÚLTIMO SINAL TÉCNICO: VENDA"): st.info("↓ ÚLTIMO SINAL: VENDA · HISTÓRICO")
                    else: st.warning("AGUARDAR")
                    if source=="biquote" and direction=="AGUARDAR":
                        st.caption(row["Dados"])
                        diag=diagnostics.get(selected)
                        if diag:
                            _,raw_score,votes,conf=diag
                            from market import TRIGGER_BREAKOUT, TRIGGER_PULLBACK, TRIGGER_REJECTION, TRIGGER_CROSS
                            triggers=[name for name in (TRIGGER_BREAKOUT,TRIGGER_PULLBACK,TRIGGER_REJECTION,TRIGGER_CROSS) if votes.get(name,0)]
                            st.caption("Diagnóstico: tendência "+conf.get("Tendência","Indefinida")+
                                       " · padrão "+conf.get("Padrão de candle","Nenhum")+
                                       " · gatilhos "+(", ".join(triggers) if triggers else "nenhum na última vela fechada")+
                                       " · confluência "+str(raw_score))
                            # Levels are computed from earlier CLOSED candles.
                            # Never treat the current, forming chart bar as a
                            # confirmed breakout.
                            from market import BREAKOUT_LOOKBACK
                            if len(d)>BREAKOUT_LOOKBACK:
                                previous=d.iloc[-(BREAKOUT_LOOKBACK+1):-1]
                                resistance=float(previous.high.max())
                                support=float(previous.low.min())
                                close=float(d.close.iloc[-1])
                                closed_at=d.datetime.iloc[-1].tz_convert(BRASIL).strftime("%H:%M")
                                status=("rompimento de alta" if close>resistance else
                                        "rompimento de baixa" if close<support else
                                        "dentro do suporte/resistência")
                                st.caption(f"Última vela fechada {closed_at} · fechamento {close:.5f} · resistência {resistance:.5f} · suporte {support:.5f} · {status}")


                    if row["Fim da vela alvo (Brasília)"]!="—":
                        st.caption("Vela-alvo: "+row["Abertura da vela alvo (Brasília)"]+" — "+row["Fim da vela alvo (Brasília)"])
                        st.caption("Registro: "+row["Leitura registrada (Brasília)"]+" · "+row["Atraso após abertura"]+" após abertura. Não é hora de entrada.")
                        if direction in ("CALL","PUT") and expiry is not None:
                            signal=history.get((source,selected,minutes,expiry-pd.Timedelta(minutes=minutes)),{})
                            if signal.get("Gatilho"):
                                st.caption(("CONFLUÊNCIA FORTE · " if signal.get("Força")=="Forte" else "")+signal["Gatilho"]+f" · {abs(signal['Confluência'])}/{signal['Confluências possíveis']}")
                            if signal.get("Padrão de candle"):
                                st.caption("Tendência "+signal["Tendência"].lower()+" · "+signal["Padrão de candle"])
                    elif not active or row["Dados"]=="Aguardando novas confluências":
                        st.caption(str(row["Dados"]))
                    if auto and expiry is not None and active:
                        remaining=max(0,int((expiry-now).total_seconds()))
                        # Browser-side countdown keeps ticking independently of Streamlit chart rerenders.
                        import streamlit.components.v1 as components
                        expiry_ms=int(expiry.timestamp()*1000)
                        close_label=expiry.tz_convert(BRASIL).strftime("%H:%M:%S")
                        components.html(f"""<div id="vera-clock" style="font:13px system-ui;color:#a8bdd4">Fecha {close_label} · calculando...</div>
<script>
const end={expiry_ms};
const label={close_label!r};
function tick(){{
  const seconds=Math.max(0,Math.ceil((end-Date.now())/1000));
  const mm=String(Math.floor(seconds/60)).padStart(2,'0');
  const ss=String(seconds%60).padStart(2,'0');
  document.getElementById('vera-clock').textContent=seconds>0?'Fecha '+label+' · '+mm+':'+ss+' restantes':'Vela encerrada · aguarde atualização';
}}
tick();setInterval(tick,250);
</script>""",height=27,scrolling=False)
            zone=(expiry-pd.Timedelta(minutes=minutes),expiry,direction) if active and direction in ("CALL","PUT") else None
            # A partial is only visual. Never feed quote OHLC into d, score or history.
            chosen=next((record for record in snapshot["fetched"] if record[0]==selected),None)
            plot_now=pd.Timestamp.now(tz="UTC")
            observed=chosen[1]["observed_at"] if chosen and chosen[1] is not None else None
            partial=forming_candle(chosen[1]["forming"],minutes,observed,plot_now) if chosen and chosen[1] is not None and not chosen[3] else None
            partial_time=observed
            quote_error=None
            if quote_view and quote_view["key"]==(selected,minutes):
                quote_error=quote_view["error"]
                candidate=forming_candle(quote_view["quote"],minutes,quote_view["time"],plot_now)
                if candidate is not None and (partial is None or quote_view["time"]>=partial_time):
                    partial,partial_time=candidate,quote_view["time"]
            if partial is not None:
                # A fresh time check covers any delay while obtaining a quote.
                partial=forming_candle(partial,minutes,partial_time,pd.Timestamp.now(tz="UTC"))
            if partial is not None and partial.datetime.iloc[-1]<=d.datetime.iloc[-1]:
                partial=None
            live_bar=None
            live_state="direto no gráfico (quando disponível)" if auto and source=="biquote" else "desligado"
            partial_sampled=False
            if auto and source!="biquote":
                live_bar,live_state=stream_views.get(selected,(None,"indisponível"))
                if live_bar is not None and live_bar.opening>d.datetime.iloc[-1]:
                    # Actual stream OHLC on Kraken. Twelve Data is measured
                    # from received ticks, never a fabricated full exchange bar.
                    newer_than_rest=partial is None or (live_bar.event_at or live_bar.received_at)>=partial_time
                    if newer_than_rest:
                        streamed=live_bar.frame()
                        if live_bar.sampled and partial is not None and partial.datetime.iloc[-1]==live_bar.opening:
                            streamed.loc[streamed.index[0],"open"]=float(partial.open.iloc[-1])
                            streamed.loc[streamed.index[0],"high"]=max(float(partial.high.iloc[-1]),live_bar.high)
                            streamed.loc[streamed.index[0],"low"]=min(float(partial.low.iloc[-1]),live_bar.low)
                        partial,partial_time=streamed,live_bar.received_at
                        partial_sampled=live_bar.sampled
                    else:
                        live_bar=None
                else:
                    live_bar=None
            if source=="Twelve Data" and selected=="EUR/USD" and auto and live_bar is None:
                reading_host.warning("EUR/USD sem preço recente em transmissão: "+str(live_state)+". O gráfico permanece parado até receber uma cotação real. Confira se o plano e a chave Twelve Data permitem WebSocket.")
            elif minutes==1 and auto and live_bar is None and source!="biquote":
                reading_host.caption("M1: aguardando transmissão de preço recente. O gráfico não inventa velas quando a fonte não envia atualizações.")
            # If the feed pauses, preserve the actual opening sample so its
            # registered arrow stays on the correct candle during this interval.
            opening_sample=False
            if partial is None and expiry is not None:
                target=expiry-pd.Timedelta(minutes=minutes)
                entry_record=history.get((source,selected,minutes,target),{})
                sample=entry_record.get("_opening_bar") or entry_record.get("_observed_bar")
                if sample and target <= pd.Timestamp.now(tz="UTC") < expiry and sample["datetime"]==target:
                    partial=pd.DataFrame([sample])
                    partial_time=entry_record.get("Aviso de abertura UTC") or entry_record.get("Leitura observada UTC")
                    partial_sampled=True
                    opening_sample=True
            with price_slot:
                if partial is not None:
                    st.metric("Amostra registrada" if opening_sample else "Último preço recebido · vela em formação",f"{partial.close.iloc[-1]:.8g}")
                    if opening_sample:
                        st.caption("Última amostra preservada; aguardando preço mais recente.")
                    elif live_bar is not None:
                        age=max(0.,(pd.Timestamp.now(tz="UTC")-live_bar.received_at).total_seconds())
                        st.caption(f"● Transmissão ativa · dado recebido há {age:.1f} s.")
                        if partial_sampled: st.caption("Vela parcial dos preços recebidos; OHLC pode diferir da vela oficial.")
                    else:
                        st.caption(f"Consulta: {partial_time.tz_convert(BRASIL).strftime('%H:%M:%S')} · provisória. Transmissão: {live_state}.")
                else:
                    st.metric("Último fechamento informado",f"{d.close.iloc[-1]:.8g}")
                    st.caption(quote_error or "Sem vela em formação recebida da fonte.")
                    if auto: st.caption("Transmissão: "+live_state+" · consulta periódica como reserva.")
                if observed is not None and partial is None:
                    st.caption("Histórico: "+observed.tz_convert(BRASIL).strftime("%H:%M:%S"))
            closing_at=partial.datetime.iloc[-1]+pd.Timedelta(minutes=minutes) if partial is not None else expiry if active else None
            # Send fresh server samples as data, not as a replacement iframe.
            # The client reconciles its direct-feed samples with confirmed server bars.
            chart_partial=partial
            if stable_chart:
                chart_column=technical_host
            else:
                chart_column,alerts_column=chart_host.columns([5.5,1.1],gap="small",vertical_alignment="top")
            if stable_chart:
                # This script is inserted in the visible fast monitor, before
                # the chart; no lazy-loaded iframe is required below the fold.
                broker_chart(d,selected,minutes,forming=chart_partial,source=source,signal_history=history,
                    overlays=overlays,auto=auto,forming_time=partial_time,bridge_channel=chart_channel)
            with chart_column:
                detail(d,selected,minutes,active,compact=compact,live_direction=direction,target_zone=zone,simple=True,forming=chart_partial,
                       closing_at=closing_at,chart_key=f"terminal_{source}_{selected}_{minutes}_{compact}",overlays=overlays,source=source,forming_sampled=partial_sampled,signal_history=history,auto=auto,forming_time=partial_time,bridge_channel=chart_channel,draw_chart=not stable_chart)
        if stable_chart or details:
            if stable_chart: alerts_column=side_host.container()
            with alerts_column:
                # Keep chart placement stable, but hide the other-asset
                # list unless a real opening alert is still valid.
                visible_alerts=other_active_alerts(opportunities,details,selected,opening_signals,minutes,pd.Timestamp.now(tz="UTC"))
                if visible_alerts:
                    st.markdown("**🔔 Sinais de outros ativos**")
                    st.caption("Clique para abrir o gráfico.")
                    for asset,alert_row,direction_alert,action in visible_alerts:
                        icon="🟢" if direction_alert=="CALL" else "🔴"
                        with st.container(border=True):
                            st.button(f"{icon} {asset} · {action}",
                                      key="side_alert_"+source+"_"+category+"_"+str(minutes)+"_"+asset,
                                      width="stretch",help="Abrir gráfico de "+asset,
                                      on_click=queue_chart_selection,args=(chart_pending_key,asset))
                            st.caption("Confluência "+alert_row["Confluência"]+" · até "+alert_row["Fim da vela alvo (Brasília)"])
        with (table_host if stable_chart else nullcontext()):
            if not details: st.caption("Leitura técnica, sem ordens de operação. Opções binárias têm alto risco.")
            # The watchlist remains accessible without pushing the chart down.
            if len(symbols)>1 or not details:
                with st.expander("Leituras dos ativos"):
                    st.dataframe(overview,hide_index=True,width="stretch",height=min(390,36*(len(overview)+1)+3))
            with st.expander("Tabela completa de leituras"):
                st.dataframe(ranking,hide_index=True,width="stretch")
            with st.expander("Histórico de leituras"):
                records=[{k:v for k,v in item.items() if k!="target" and not k.startswith("_")} for item in history.values() if item["Fonte"]==source]
                h,n=rate(records)
                a,b,c=st.columns(3)
                a.metric("Acertos observados",f"{h}/{n}")
                b.metric("Taxa observada",f"{100*h/n:.1f}%" if n else "—")
                c.metric("Pendentes",sum(r["Avaliação"]=="Pendente" for r in records))
                st.caption("Compara a direção da vela seguinte exata (abertura × fechamento) com a leitura registrada antes do encerramento dessa vela; exclui empates e dados faltantes. Não simula preço de entrada, retorno ou acurácia futura. Atualize os mesmos ativos/períodos para obter resultados. O histórico é salvo por conta. Setas e resultados aparecem quando a vela correspondente estiver disponível no gráfico; registros mais antigos continuam aqui.")
                if records:
                    history_frame=pd.DataFrame(sorted(records,key=lambda r:r["Registro UTC"],reverse=True))
                    st.dataframe(history_frame,hide_index=True,width="stretch")
                    st.download_button("Exportar histórico de leituras",history_frame.to_csv(index=False).encode("utf-8"),"leituras_monitor.csv","text/csv",key="monitor_export")
                else: st.info("Nenhuma leitura direcional registrada ainda. Aguarde novas velas e mantenha a página aberta.")
        flush_account_state()
        if st.session_state.get("vera_storage_error"):
            st.caption("Histórico não sincronizado no momento. Mantenha o app aberto e tente sincronizar na sua conta.")
    if stable_chart:
        with monitor_header: monitor()
    else:
        monitor()
    remember_monitor_settings()

elif page=="Analisar gráfico por foto" and is_admin:
    show_camera_analysis()
elif page=="Simulador de opções binárias" and is_admin:
    hero("Treinar","Pratique a leitura da próxima vela sem utilizar dinheiro real.")
    st.markdown('<div class="demo-strip">● &nbsp; MODO DEMONSTRAÇÃO &nbsp; · &nbsp; SEM CORRETORA &nbsp; · &nbsp; PONTOS FICTÍCIOS</div>',unsafe_allow_html=True)
    with st.expander("Configurações do treino"):
        mode=st.radio("Dados do exercício",["Cenário sintético","Meu histórico CSV"],horizontal=True)
        co1,co2=st.columns(2)
        if mode=="Cenário sintético":
            demo_symbol=co1.selectbox("Paridade de referência",CATALOG["Forex"])
            upload=None
        else:
            demo_symbol=co1.text_input("Identificação do ativo","EUR/USD",max_chars=30)
            upload=st.file_uploader("Arquivo OHLC histórico (até 5 MB)",type=["csv"],key="demo_file")
        demo_minutes=INTERVALS[co2.selectbox("Temporalidade das velas",["1 minuto","5 minutos","15 minutos"],index=1,key="demo_period")]
        st.caption("Cenário sintético: índice normalizado, trajetória artificial, sem vínculo com a cotação da paridade escolhida. CSV: use velas fechadas consecutivas na temporalidade selecionada e dados de uso autorizado.")
        if "demo_replay" in st.session_state:
            start_demo=st.button("Reiniciar treino (apaga histórico)",key="demo_start")
    if "demo_replay" not in st.session_state:
        start_demo=st.button("Iniciar treino",type="primary",key="demo_start",width="stretch")
    if start_demo:
        try:
            if mode=="Cenário sintético":
                raw=synthetic_candles(demo_symbol,demo_minutes,secrets.randbits(32))
            else:
                if upload is None or upload.size>5_000_000:
                    raise ValueError("Carregue um CSV de até 5 MB.")
                raw=pd.read_csv(BytesIO(upload.getvalue()),sep=None,engine="python")
            st.session_state.demo_replay=new_replay(raw)
            st.session_state.demo_meta=(mode,demo_symbol or "Histórico",demo_minutes)
            st.rerun()
        except Exception:
            st.error("Não foi possível iniciar. Verifique se o CSV tem mais de 50 velas OHLC positivas e válidas, ou selecione um cenário sintético.")
    if "demo_replay" not in st.session_state:
        st.info("Comece com um cenário de velas fictícias. Nenhum dinheiro real será utilizado.")
        st.stop()
    replay=st.session_state.demo_replay
    mode,symbol,minutes=st.session_state.demo_meta
    d=visible(replay)
    h,n=rate(replay["trades"],"Resultado")
    a,b,c=st.columns(3)
    a.metric("Saldo fictício (pts)",f"{replay['balance']:,.2f}")
    b.metric("Escolhas concluídas",len(replay["trades"]))
    c.metric("Acertos das escolhas",f"{h}/{n}")
    remaining=len(replay["data"])-replay["cursor"]
    st.progress(replay["cursor"]/len(replay["data"]),text=f"{remaining} velas ainda ocultas · avance uma vela por vez")
    left,right=st.columns([2.4,1],gap="medium")
    with left:
        st.subheader(f"{symbol} · M{minutes} · {mode}")
        if mode=="Cenário sintético": st.caption("Gráfico de índice artificial, não preço de mercado. O rótulo da paridade é apenas ilustrativo.")
        chart(d.tail(100),symbol)
    with right:
        label,score,_=replay_reading(replay)
        with st.container(border=True):
            st.markdown("**Leitura da regra técnica**")
            if not remaining: st.info("Exercício concluído · nenhuma vela seguinte.")
            elif replay["pending"]: st.info("Escolha fictícia registrada; avance a vela.")
            elif label=="VIÉS DE ALTA": st.success("COMPRA AGORA (CALL) · SIMULAÇÃO")
            elif label=="VIÉS DE BAIXA": st.error("VENDA AGORA (PUT) · SIMULAÇÃO")
            else: st.warning("AGUARDAR")
            st.caption(f"Confluência: {score:+d}/{TOTAL_CONFLUENCES} · Não é probabilidade")
            st.divider()
            st.markdown("**Qual será a direção da próxima vela?**")
            if remaining:
                st.info(f"Vela-alvo nº {replay['cursor']+1} · ainda oculta. Sua escolha fictícia é registrada antes de revelar a abertura e o fechamento.")
            with st.expander("Como a pontuação funciona"):
                st.caption("Compara abertura e fechamento da vela seguinte. Ganho fictício de 80% se acertar, perda dos pontos se errar e devolução se empatar.")
            pending=replay["pending"]
            if pending:
                st.info(f"{pending['direction']} registrado · {pending['stake']} pontos reservados. Avance para revelar o resultado.")
            elif remaining and replay['balance']>=1:
                max_stake=min(1000,int(replay['balance']))
                stake=st.number_input("Pontos fictícios",min_value=1,max_value=max_stake,value=min(100,max_stake),step=1,key="demo_stake_"+str(replay['cursor'])+"_"+str(max_stake))
                x,y=st.columns(2)
                call=x.button("↗ COMPRA · CALL",width="stretch",type="primary")
                put=y.button("↘ VENDA · PUT",width="stretch")
                if call or put:
                    register_choice(replay,"CALL" if call else "PUT",int(stake))
                    st.rerun()
            elif not remaining: st.success("Exercício concluído.")
            else: st.info("Saldo fictício insuficiente. Continue observando ou reinicie o exercício.")
            if st.button(f"Revelar vela nº {replay['cursor']+1}" if remaining else "Exercício concluído",width="stretch",disabled=not remaining,type="primary"):
                advance(replay)
                st.rerun()
    op_tab,rule_tab=st.tabs(["Minhas escolhas","Desempenho da regra técnica"])
    with op_tab:
        if replay["trades"]:
            frame=pd.DataFrame(replay["trades"][::-1])
            st.dataframe(frame,hide_index=True,width="stretch")
            st.download_button("Exportar escolhas CSV",frame.to_csv(index=False).encode("utf-8"),"demonstracao_escolhas.csv","text/csv",key="demo_trades_export")
        else: st.info("Escolha CALL ou PUT e avance para registrar seu primeiro resultado. Você também pode avançar sem escolher.")
    with rule_tab:
        hits,total=rate(replay["observations"])
        x,y=st.columns(2)
        x.metric("Acertos / leituras direcionais",f"{hits}/{total}")
        y.metric("Taxa observada",f"{100*hits/total:.1f}%" if total else "—")
        st.caption("Cada leitura é calculada antes de revelar a vela seguinte. Empates e AGUARDAR ficam fora da taxa. Cenários sintéticos não validam desempenho no mercado real.")
        if replay["observations"]:
            obs=pd.DataFrame(replay["observations"][::-1])
            st.dataframe(obs,hide_index=True,width="stretch")
            st.download_button("Exportar verificações CSV",obs.to_csv(index=False).encode("utf-8"),"demonstracao_leituras.csv","text/csv",key="demo_rule_export")
    st.caption("Sessão temporária: saldo e histórico não são salvos no banco e podem ser perdidos ao atualizar a página, desconectar ou sair. Exporte os arquivos antes de fechar. Não há depósitos, saques ou execução real.")

elif page=="Laboratório de velas":
    hero("Laboratório de velas","Aprenda a ler uma vela já fechada, sem prever a seguinte.")
    if "vera_lab_seed" not in st.session_state: st.session_state.vera_lab_seed=secrets.randbits(32)
    if st.button("Gerar novo exercício",key="vera_lab_reset"):
        st.session_state.vera_lab_seed=secrets.randbits(32)
        st.session_state.pop("vera_lab_step",None)
        st.rerun()
    dataset=synthetic_candles("Índice didático",5,st.session_state.vera_lab_seed,count=150)
    index=st.slider("Escolha a última vela visível",50,len(dataset),75,key="vera_lab_step")
    data=indicators(dataset.iloc[:index].copy())
    left,right=st.columns([2.35,1],gap="medium")
    with left:
        chart(data.tail(65),"Índice fictício",chart_key="vera_lab_chart",overlays=st.checkbox("Mostrar médias e bandas",value=True,key="vera_lab_overlays"))
        st.caption("Cenário sintético, sem ligação a qualquer ativo ou preço negociável.")
    with right:
        candle=data.iloc[-1]
        span=float(candle.high-candle.low)
        body=abs(float(candle.close-candle.open))
        upper=float(candle.high-max(candle.open,candle.close))
        lower=float(min(candle.open,candle.close)-candle.low)
        st.subheader("Anatomia da vela")
        st.metric("Corpo",f"{body/span:.0%}" if span>0 else "0%")
        st.metric("Pavio superior",f"{upper/span:.0%}" if span>0 else "0%")
        st.metric("Pavio inferior",f"{lower/span:.0%}" if span>0 else "0%")
        st.caption("Uma vela verde fechou acima da abertura. Uma vermelha fechou abaixo. O corpo e os pavios descrevem apenas aquele intervalo.")
        st.divider()
        st.markdown("**Exercício** · Nesta vela, o fechamento ficou onde em relação à abertura?")
        choice=st.radio("Selecione sua resposta",["Acima","Abaixo","Igual"],index=None,key=f"vera_lab_quiz_{index}_{st.session_state.vera_lab_seed}")
        correct="Acima" if candle.close>candle.open else "Abaixo" if candle.close<candle.open else "Igual"
        if choice:
            if choice==correct: st.success("Correto! Você interpretou uma vela já fechada.")
            else: st.info("Compare abertura e fechamento. A resposta é: "+correct+".")
    st.caption("Indicadores representam cálculos dos valores fictícios; não são recomendações ou previsões.")
elif page=="Análise CSV":
    hero("Análise de histórico","Importe velas para estudar indicadores de períodos concluídos.")
    c1,c2,c3=st.columns(3)
    group=c1.selectbox("Mercado",list(CATALOG)+["Outro"])
    symbol=c2.selectbox("Ativo",CATALOG[group]) if group in CATALOG else c2.text_input("Ativo","Outro")
    minutes=INTERVALS[c3.selectbox("Temporalidade",list(INTERVALS),index=1)]
    uploaded=st.file_uploader("Carregar histórico OHLC (até 5 MB)",type=["csv"])
    st.caption("Colunas open, high, low, close; mínimo 35 velas fechadas. "+("Inclua a coluna datetime com horários anteriores às últimas 24 horas. " if not is_admin else "Antigas primeiro se não houver horário. ")+"Horário sem fuso é interpretado como UTC. Use somente dados de uso autorizado.")
    if uploaded:
        if uploaded.size>5_000_000:
            st.error("Arquivo acima de 5 MB. Reduza a quantidade de velas antes de importar.")
            st.stop()
        try:
            raw=pd.read_csv(uploaded,sep=None,engine="python")
            d=indicators(raw)
            if not is_admin:
                if "datetime" not in d.columns or d.datetime.max()>pd.Timestamp.now(tz="UTC")-pd.Timedelta(days=1):
                    st.error("Na Academy, o CSV deve conter horários verificáveis e terminar há pelo menos 24 horas.")
                    st.stop()
                st.caption(f"{len(d)} velas históricas · sem sinais de entrada.")
                chart(d.tail(120),symbol,minutes=minutes,chart_key="academy_csv_chart")
                with st.expander("Valores dos indicadores",expanded=True):
                    fields=[x for x in ["datetime","open","high","low","close","EMA 9","EMA 21","EMA 50","RSI 14","MACD","Sinal MACD","Banda superior","Banda inferior"] if x in d.columns]
                    st.dataframe(d[fields].tail(50),width="stretch")
                    st.download_button("Exportar indicadores",d[fields].to_csv(index=False).encode("utf-8"),"indicadores_historicos.csv",key="academy_csv_export")
            else:
                st.caption(f"{len(d)} velas válidas • Dados históricos, não cotações atuais.")
                detail(d,symbol,minutes,historic=True)
        except Exception as e: st.error("Não foi possível analisar o CSV. Confira o separador, colunas, horários e quantidade de velas.")
    else:
        with st.container(border=True):
            st.info("Adicione um CSV para visualizar seu gráfico e indicadores.")

elif page=="Administração" and is_admin:
    hero("Administração","Gerencie as demonstrações e os acessos da Academy.")
    tab_accounts,tab_marketing,tab_payment=st.tabs(["Cadastros e acessos","Divulgação","Pagamentos"])
    with tab_accounts:
        st.caption("Liberação manual. Nenhuma cobrança, renovação automática ou integração de pagamento está ativa.")
        try:
            db=create_client(URL,SERVICE)
            rows=db.table("profiles").select("id,email,status,created_at").order("created_at",desc=True).execute().data or []
            candidates=[r for r in rows if r["email"].lower()!=ADMIN]
            x,y,z=st.columns(3)
            x.metric("Cadastros",len(candidates))
            y.metric("Bloqueados",sum(r["status"]=="blocked" for r in candidates))
            z.metric("Preço previsto",PRICE_BRL)
            if not candidates:
                st.info("Nenhum interessado cadastrado. Compartilhe o link público para receber solicitações.")
            else:
                search=st.text_input("Buscar cadastro por e-mail",key="vera_admin_search").strip().lower()
                filtered=[r for r in candidates if search in r["email"].lower()]
                if not filtered:
                    st.info("Nenhum cadastro corresponde à busca.")
                else:
                    ids=[r["id"] for r in filtered]
                    by_id={r["id"]:r for r in filtered}
                    selected_id=st.selectbox("Selecione o cliente",ids,format_func=lambda k:by_id[k]["email"],key="vera_admin_customer")
                    row=by_id[selected_id]
                    target=db.auth.admin.get_user_by_id(selected_id).user
                    if not target or (getattr(target,"email","") or "").lower()==ADMIN:
                        raise ValueError("Conta alvo inválida.")
                    metadata=getattr(target,"app_metadata",{}) or {}
                    plan=plan_of(metadata)
                    state=access_status(row["status"],metadata)
                    with st.container(border=True):
                        st.write(row["email"])
                        labels={"approved":"Ativo","pending":"Aguardando liberação","blocked":"Bloqueado","expired":"Vencido"}
                        st.markdown("**Situação:** "+labels.get(state,"Indisponível"))
                        if not getattr(target,"email_confirmed_at",None):
                            st.warning("O cliente ainda precisa confirmar o e-mail.")
                        if plan:
                            st.write("Plano: "+("Demonstração" if plan["kind"]=="trial" else "Mensal manual"))
                            st.write("Vencimento: "+plan["expires_at"].astimezone(BRASIL).strftime("%d/%m/%Y às %H:%M"))
                        elif state=="approved":
                            st.caption("Acesso legado sem vencimento — pode ser convertido em um período mensal.")
                        def verified_target():
                            if check_access(get_verified_user())!="admin": raise PermissionError("Acesso não autorizado.")
                            fresh=db.auth.admin.get_user_by_id(selected_id).user
                            profile=db.table("profiles").select("status").eq("id",selected_id).single().execute().data
                            if not fresh or (getattr(fresh,"email","") or "").lower()==ADMIN: raise ValueError("Conta inválida.")
                            return fresh,profile["status"]
                        if row["status"]=="blocked":
                            if st.button("Desbloquear cadastro",key="vera_unblock_"+selected_id,width="stretch"):
                                verified_target()
                                db.table("profiles").update({"status":"pending"}).eq("id",selected_id).execute()
                                st.rerun()
                        else:
                            b1,b2=st.columns(2)
                            if b1.button("Liberar 7 dias grátis",key="vera_trial_"+selected_id,disabled=not can_trial(metadata) or not bool(getattr(target,"email_confirmed_at",None)),width="stretch",type="primary"):
                                fresh,status=verified_target()
                                if status=="blocked" or not getattr(fresh,"email_confirmed_at",None): raise PermissionError("Cadastro indisponível.")
                                record=grant_membership(getattr(fresh,"app_metadata",{}) or {},"trial")
                                db.auth.admin.update_user_by_id(selected_id,{"app_metadata":{MEMBERSHIP_KEY:record}})
                                st.session_state.vera_admin_notice="Demonstração liberada por sete dias."
                                st.rerun()
                            if b2.button("Bloquear acesso",key="vera_block_"+selected_id,width="stretch"):
                                verified_target()
                                db.table("profiles").update({"status":"blocked"}).eq("id",selected_id).execute()
                                st.rerun()
                            st.divider()
                            agreed=st.checkbox("Confirmo que esta liberação de 30 dias está autorizada (cortesia ou pagamento previamente verificado).",key="vera_month_confirm_"+selected_id)
                            if st.button("Liberar / renovar 30 dias",key="vera_month_"+selected_id,disabled=not agreed or not bool(getattr(target,"email_confirmed_at",None)),width="stretch"):
                                fresh,status=verified_target()
                                if status=="blocked" or not getattr(fresh,"email_confirmed_at",None): raise PermissionError("Cadastro indisponível.")
                                record=grant_membership(getattr(fresh,"app_metadata",{}) or {},"monthly")
                                db.auth.admin.update_user_by_id(selected_id,{"app_metadata":{MEMBERSHIP_KEY:record}})
                                st.session_state.vera_admin_notice="Período mensal concedido; vencimento atualizado."
                                st.session_state.pop("vera_month_confirm_"+selected_id,None)
                                st.rerun()
            if st.session_state.get("vera_admin_notice"):
                st.success(st.session_state.pop("vera_admin_notice"))
        except Exception:
            st.error("Não foi possível consultar ou alterar os acessos. Verifique as permissões do administrador no Supabase.")
    with tab_marketing:
        st.subheader("Link de apresentação")
        st.code("https://ai-trader-pro-ak7hgpgewsmcucmxawqdrj.streamlit.app/",language=None)
        st.caption("Divulgue a Academy para recrutar participantes da fase de demonstração. Não divulgue nem venda o monitor privado.")
        st.markdown("**Mensagem para WhatsApp**")
        st.code("Estou convidando pessoas para testar a V.E.R.A IA Academy. Aprenda a interpretar velas, explore indicadores e pratique com gráficos fictícios, sem usar dinheiro real. Solicite uma demonstração gratuita de 7 dias no link. Acesso sujeito à aprovação.",language=None)
        st.markdown("**Legenda para Instagram e TikTok**")
        st.code("Você sabe o que o corpo e os pavios de uma vela representam? Conheça a V.E.R.A IA Academy: um laboratório de estudos com gráficos didáticos e indicadores históricos. Solicite sua demonstração gratuita na página do perfil. Sem sinais ao vivo ou promessa de lucro.",language=None)
        st.markdown("**Roteiro de vídeo curto (25 segundos)**")
        st.code("0–5 s: Mostre uma vela fictícia e pergunte: o que significam os pavios?\n5–15 s: Abra o Laboratório e destaque corpo, pavios e fechamento.\n15–20 s: Mostre a atividade de interpretação de uma vela fechada.\n20–25 s: Convide a solicitar a demonstração gratuita; explique que é uma ferramenta de estudos, não de sinais.",language=None)
        st.markdown("**Checklist antes de cobrar**")
        st.markdown("- Testar com pequenos grupos e confirmar a qualidade do serviço.\n- Verificar enquadramento legal, direitos de dados e aceitação da plataforma de pagamentos.\n- Definir condições de acesso, cancelamento, privacidade e suporte.\n- Configurar checkout e confirmação segura do pagamento; não há cobrança ativa nesta versão.")
        st.info("Preço de lançamento previsto: "+PRICE_BRL+"/mês. Não prometa resultado financeiro.")

    with tab_payment:
        st.subheader("Recebimento por link — preparação")
        st.info("Cobranças desativadas na Academy. Esta área apenas prepara instruções e mensagens; não movimenta dinheiro, publica checkout ou libera contas automaticamente.")
        st.markdown("**1. Confirme a aceitação do produto**")
        st.caption("Antes de cobrar, confirme com o Mercado Pago a elegibilidade da edição estritamente educacional. Valide também o enquadramento legal, os direitos de uso e as condições de privacidade, suporte e cancelamento.")
        st.link_button("Conhecer link de pagamento do Mercado Pago","https://www.mercadopago.com.br/ferramentas-para-vender/link-de-pagamento",width="stretch")
        st.markdown("Mensagem de consulta à plataforma (copie somente se desejar enviar):")
        st.code("Olá! Gostaria de confirmar se posso receber por link de pagamento para o produto V.E.R.A IA Academy. Trata-se de software educacional de leitura de velas fictícias e indicadores históricos, sem sinais de negociação ao vivo, conexão com corretoras, apostas ou promessas de rendimento. O monitor privado do administrador não faz parte do produto oferecido. O acesso educacional custa R$ 29,90 por 30 dias, sem renovação automática. Página pública: "+APP_URL+" A atividade é elegível? Há exigências específicas para cadastro, reembolso ou apresentação do produto?",language=None)
        st.markdown("**2. Prepare a cobrança de 30 dias**")
        st.caption("Somente após as verificações acima: no Mercado Pago, abra Cobrar → Link de pagamento → Criar novo. Confira se o valor é R$ 29,90, em reais, e o pagamento é único.")
        st.code(PRODUCT,language=None)
        st.code(DESCRIPTION,language=None)
        st.markdown("**3. Simule o valor recebido**")
        q,fee=st.columns(2)
        quantity=q.number_input("Clientes pagantes (simulação)",min_value=1,max_value=10000,value=10,step=1,key="vera_payment_customers")
        rate=fee.number_input("Taxa por venda (%) — informe a da sua conta",min_value=0.,max_value=100.,value=0.99,step=.01,key="vera_payment_fee")
        gross,fees,net=estimated_receipt(quantity,rate)
        def brl(n): return "R$ "+f"{n:,.2f}".replace(",","_").replace(".",",").replace("_",".")
        a,b,c=st.columns(3)
        a.metric("Receita bruta",brl(gross))
        b.metric("Taxas estimadas",brl(fees))
        c.metric("Após taxas estimadas",brl(net))
        st.caption("Cenário ilustrativo, não previsão de vendas. A taxa de 0,99% é um exemplo do Pix anunciado; confira as taxas reais. Não inclui impostos, reembolsos, custos fixos ou outras tarifas.")
        st.markdown("**4. Prepare mensagem individual (não enviada automaticamente)**")
        eligible=st.checkbox("Confirmei a aceitação do produto no meio de pagamento; as verificações legais, as condições de venda e o canal de suporte estão definidos.",key="vera_payment_ready")
        link=st.text_input("Link curto de cobrança gerado na sua conta Mercado Pago",placeholder="https://mpago.la/...",disabled=not eligible,key="vera_payment_link")
        if eligible and link:
            if not valid_payment_link(link):
                st.warning("Use o link curto oficial mpago.la ou mpago.br, sem parâmetros. Se sua conta fornecer outro formato, confira com o provedor.")
            else:
                st.caption("Confira no seu painel o beneficiário, o valor e a cobrança antes de compartilhar; o formato do link não comprova sua autenticidade ou titularidade.")
                st.code(payment_message(link),language=None)
        st.markdown("**5. Confirme e libere manualmente**")
        st.markdown("""1. Confira a transação como aprovada no painel do Mercado Pago, o valor e o cliente correspondente. Não confie apenas em imagens de comprovantes.
2. Registre o identificador da transação em seu controle de vendas e evite liberar duas vezes pelo mesmo pagamento.
3. Abra **Cadastros e acessos**, selecione o e-mail correto e utilize **Liberar / renovar 30 dias**. Se houver saldo de dias, o novo período é somado ao anterior.""")
        st.caption("Esta edição não consulta o Mercado Pago, não registra transações e não cobra nada. Nenhum código ou credencial de pagamento é necessário.")

elif not is_admin:
    hero("Guia de estudo","Conceitos básicos de análise gráfica, sem recomendar operações.")
    st.markdown("""**Velas:** descrevem abertura, máxima, mínima e fechamento dentro de um intervalo.

**Corpo e pavios:** o corpo é a distância entre abertura e fechamento; os pavios mostram as extremidades além do corpo.

**Médias móveis:** resumem valores observados em períodos anteriores. São descritivas, não previsões.

**RSI:** indicador de força relativa calculado com os movimentos anteriores.

**MACD:** compara médias exponenciais para descrever mudanças no movimento observado.

**Bandas de Bollinger:** descrevem a dispersão histórica ao redor de uma média.

Os indicadores podem divergir e não antecipam com certeza o comportamento futuro. A Academy utiliza exercícios fictícios e arquivos históricos autorizados; não oferece sinais de entrada ou execução de operações.""")
else:
    hero("Metodologia","Entenda os indicadores e os limites de cada leitura.")
    st.markdown("""**Rompimento:** fechamento acima da máxima ou abaixo da mínima das 20 velas fechadas anteriores.

**Filtro LTA/LTB:** o rompimento é bloqueado se a vela ou um salto de preço atravessar/tocar a região de uma linha de tendência ativa. A tendência é estimada com os dois últimos fundos ascendentes (LTA) ou topos descendentes (LTB), confirmados por três velas fechadas de cada lado. Considera até 90 velas anteriores, último pivô de até 30 velas e tolerância de 20% da amplitude mediana das 20 anteriores. Um cruzamento de médias simultâneo não contorna esse bloqueio. As linhas não são exibidas no gráfico.

**Toque e rejeição:** a vela toca a zona de suporte/resistência (20% da amplitude mediana das 20 velas anteriores), fecha de volta dentro da faixa na direção contrária ao toque e tem pavio de rejeição de pelo menos 40% da própria amplitude. Toque simultâneo nas duas regiões é descartado.

**Tendência obrigatória:** EMA 21 acima/abaixo da EMA 50 na vela anterior, EMA 50 subindo/descendo em três velas fechadas anteriores consecutivas e fechamento do candle atual do mesmo lado da EMA 50. São necessárias pelo menos 54 velas fechadas para o filtro. Uma tendência indefinida bloqueia todos os sinais.

**Rearme obrigatório:** depois de qualquer leitura direcional, o próximo sinal só é liberado quando pelo menos uma vela fechada perder a condição completa de entrada e uma vela posterior voltar a confirmá-la. A direção oposta, espera pela fonte, WIN ou LOSS por si só não liberam novo sinal. O controle é separado por fonte, ativo e período.

**Padrão de candle obrigatório:** engolfo direcional, martelo/estrela cadente com pavio de rejeição, estrela da manhã/noite com três candles completos ou vela de impulso com corpo de pelo menos 70% da amplitude e fechamento perto do extremo. Apenas padrões concluídos na última vela fechada, na direção da tendência, qualificam.

**Cruzamento das EMAs 9 e 21:** inversão atual da relação entre as duas médias; apenas estarem alinhadas não é um cruzamento.

**Preço e corpo da vela:** fechamento acima/abaixo de ambas as EMAs e corpo direcional de pelo menos 50% da amplitude da vela são duas confirmações adicionais.

**MACD:** compara a diferença entre médias exponenciais com sua linha de sinal.

**RSI 14:** mede a força relativa dos movimentos recentes.

**Bandas de Bollinger:** mostram dispersão do preço em torno da média.

Rompimento ou rejeição são gatilhos independentes, sem exigir cruzamento, mas toda leitura precisa estar a favor da tendência e de um padrão de candle confirmado. Cruzamento isolado exige quatro dos sete critérios alinhados. Rompimento e cruzamento simultâneos, na mesma direção, recebem o rótulo CONFLUÊNCIA FORTE, que indica combinação de gatilhos e não probabilidade. Gatilhos conflitantes bloqueiam a leitura. As confirmações são relacionadas entre si, não evidências independentes. As bandas são apenas contexto visual e não entram na pontuação. Não é ChatGPT, não é um modelo treinado, não calcula confiança probabilística e não prevê com certeza a próxima vela. Dados antigos ou indisponíveis não geram leituras atuais. O app não executa operações reais nem acessa contas de corretoras. O simulador trabalha com pontos fictícios, cenários sintéticos ou CSVs históricos próprios.""")
    st.warning("Opções binárias envolvem risco elevado de perda. Use este terminal apenas para estudo e testes em demonstração.")
    st.caption("Fonte de dados: Kraken, biquote ou Twelve Data, conforme seleção e direitos de acesso.")
st.divider()
st.caption("V.E.R.A IA · Análise educacional e treino. Sem execução de operações reais.")



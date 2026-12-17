import os
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from supabase import create_client

st.set_page_config(page_title="AI TRADER PRO", page_icon="📈", layout="wide")
def secret(k):
    try: return st.secrets[k]
    except Exception: return os.getenv(k)
URL, ANON, SERVICE = secret("SUPABASE_URL"), secret("SUPABASE_ANON_KEY"), secret("SUPABASE_SERVICE_ROLE_KEY")
ADMIN = str(secret("ADMIN_EMAIL") or "").strip().lower()
st.title("📈 AI TRADER PRO")
st.caption("Analisador educacional de mercado • Acesso privado")
if not all([URL, ANON, SERVICE, ADMIN]):
    st.error("Login ainda não configurado. Crie um projeto Supabase, execute supabase_setup.sql no SQL Editor e adicione SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY e ADMIN_EMAIL em Streamlit → Settings → Secrets. Nunca compartilhe a SERVICE_ROLE_KEY.")
    st.stop()
try:
    auth = create_client(URL, ANON)
    admin_db = create_client(URL, SERVICE)
except Exception as e:
    st.error(f"Falha ao conectar autenticação: {e}"); st.stop()
if "user" not in st.session_state: st.session_state.user = None
def signout():
    st.session_state.user = None
    st.rerun()
if st.session_state.user is None:
    t1,t2 = st.tabs(["Entrar","Solicitar acesso"])
    with t1:
        with st.form("login"):
            em=st.text_input("E-mail"); pw=st.text_input("Senha",type="password")
            go=st.form_submit_button("Entrar",use_container_width=True)
        if go:
            try:
                st.session_state.user=auth.auth.sign_in_with_password({"email":em.strip(),"password":pw}).user
                st.rerun()
            except Exception: st.error("Login não realizado. Confira os dados e confirme seu e-mail.")
    with t2:
        with st.form("signup"):
            em2=st.text_input("E-mail",key="new_email"); p1=st.text_input("Senha (mínimo 8 caracteres)",type="password"); p2=st.text_input("Repita a senha",type="password")
            go2=st.form_submit_button("Solicitar cadastro",use_container_width=True)
        if go2:
            if len(p1)<8: st.error("Use pelo menos 8 caracteres.")
            elif p1!=p2: st.error("As senhas não coincidem.")
            else:
                try:
                    auth.auth.sign_up({"email":em2.strip(),"password":p1})
                    st.success("Cadastro recebido. Confirme o e-mail, se solicitado, e aguarde a aprovação do administrador.")
                except Exception: st.error("Não foi possível cadastrar. Verifique o e-mail e tente novamente.")
    st.stop()
user=st.session_state.user
email=(getattr(user,"email","") or "").lower()
is_admin=email==ADMIN
st.sidebar.write(email)
st.sidebar.button("Sair",on_click=signout)
if is_admin:
    st.sidebar.success("Administrador")
    st.subheader("Aprovação de usuários")
    try:
        rows=admin_db.table("profiles").select("id,email,status,created_at").order("created_at",desc=True).execute().data or []
        if not rows: st.info("Nenhum cadastro ainda.")
        for row in rows:
            x,y,z=st.columns([3,2,2]); x.write(row["email"]); y.write(row["status"])
            if row["email"].lower()==ADMIN: z.caption("Administrador")
            elif row["status"]=="approved":
                if z.button("Bloquear",key="b"+row["id"]):
                    admin_db.table("profiles").update({"status":"blocked"}).eq("id",row["id"]).execute(); st.rerun()
            else:
                if z.button("Aprovar",key="a"+row["id"]):
                    admin_db.table("profiles").update({"status":"approved"}).eq("id",row["id"]).execute(); st.rerun()
    except Exception as e: st.error(f"Erro ao listar usuários: {e}")
else:
    try: status=auth.table("profiles").select("status").eq("id",user.id).single().execute().data["status"]
    except Exception: status="pending"
    if status!="approved":
        st.error("Acesso bloqueado." if status=="blocked" else "Cadastro aguardando aprovação do administrador.")
        st.stop()
st.warning("Ferramenta educacional, não é recomendação financeira. Nenhum indicador prevê com certeza a próxima vela. Não conecte sua conta da corretora.")
with st.sidebar:
    st.header("Configurações")
    asset=st.selectbox("Ativo",["EUR/USD","GBP/USD","USD/JPY","BTC/USD","ETH/USD","XAU/USD","WTI","Brent","Ação (CSV)","Outro"])
    timeframe=st.selectbox("Temporalidade",["1 minuto","5 minutos","15 minutos","1 hora"])
    st.caption("Dados ao vivo e scanner mult mercado ainda não estão conectados.")
st.subheader("Análise por arquivo CSV")
uploaded=st.file_uploader("Carregar histórico CSV",type=["csv"])
def indicators(df):
    d=df.copy()
    for c in ["open","high","low","close"]: d[c]=pd.to_numeric(d[c],errors="coerce")
    d=d.dropna(subset=["open","high","low","close"]).reset_index(drop=True)
    if len(d)<30: raise ValueError("Envie pelo menos 30 velas válidas.")
    d["EMA 9"]=d.close.ewm(span=9,adjust=False).mean(); d["EMA 21"]=d.close.ewm(span=21,adjust=False).mean()
    delta=d.close.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    d["RSI 14"]=(100-100/(1+gain/loss.replace(0,np.nan))).fillna(50)
    fast=d.close.ewm(span=12,adjust=False).mean(); slow=d.close.ewm(span=26,adjust=False).mean()
    d["MACD"]=fast-slow; d["Sinal MACD"]=d.MACD.ewm(span=9,adjust=False).mean()
    mid=d.close.rolling(20).mean(); sd=d.close.rolling(20).std()
    d["Banda superior"]=mid+2*sd; d["Banda inferior"]=mid-2*sd
    return d
if uploaded:
    try:
        raw=pd.read_csv(uploaded); raw.columns=[str(c).strip().lower() for c in raw.columns]
        missing=[c for c in ["open","high","low","close"] if c not in raw.columns]
        if missing: st.error("Colunas ausentes: "+", ".join(missing))
        else:
            d=indicators(raw); last,prev=d.iloc[-1],d.iloc[-2]
            score=sum([1 if last["EMA 9"]>last["EMA 21"] else -1,1 if last.MACD>last["Sinal MACD"] else -1,1 if last["RSI 14"]>50 else -1,1 if last.close>prev.close else -1])
            signal="POSSÍVEL ALTA" if score>=3 else "POSSÍVEL BAIXA" if score<=-3 else "AGUARDAR"
            st.success(f"{len(d)} velas carregadas • {asset} • {timeframe}")
            a,b,c,e=st.columns(4); a.metric("Fechamento",f"{last.close:.5f}"); b.metric("RSI",f"{last['RSI 14']:.1f}"); c.metric("EMA 9",f"{last['EMA 9']:.5f}"); e.metric("EMA 21",f"{last['EMA 21']:.5f}")
            st.subheader(signal); st.caption(f"Pontuação técnica {score:+d}/4; não é probabilidade de acerto.")
            fig=go.Figure(); fig.add_trace(go.Candlestick(x=d.index,open=d.open,high=d.high,low=d.low,close=d.close)); fig.add_trace(go.Scatter(x=d.index,y=d["EMA 9"],name="EMA 9")); fig.add_trace(go.Scatter(x=d.index,y=d["EMA 21"],name="EMA 21"))
            fig.update_layout(template="plotly_dark",height=520,xaxis_rangeslider_visible=False); st.plotly_chart(fig,use_container_width=True)
            st.dataframe(d.tail(15),use_container_width=True)
    except Exception as e: st.error(f"Erro ao analisar CSV: {e}")
else: st.info("Carregue um CSV com pelo menos 30 velas. O sistema ainda não recebe cotações ao vivo.")
st.caption("AI TRADER PRO • Acesso sujeito à aprovação. Resultados passados não garantem resultados futuros.")

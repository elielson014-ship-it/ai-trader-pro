import os
import re
import secrets
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from supabase import create_client
from demo import INITIAL_BALANCE, synthetic_candles, new_replay, visible, register_choice, advance, rate, monitor_observe, alert_wav
from alerting import alert_direction, target_timing, LABELS
from quota import MAX_WATCHLIST, RequestBudget, LocalQuotaWait
from market import ProviderRateLimit, CATALOG, KRAKEN, INTERVALS, fetch_market, fetch_forex_catalog, closed_candles, freshness, indicators, assessment, historical_check

st.set_page_config(page_title="AI TRADER PRO | Terminal", page_icon="📈", layout="wide")
st.markdown("""
<style>
.block-container{max-width:1460px;padding-top:2rem;padding-bottom:2.5rem}
[data-testid="stSidebar"]{border-right:1px solid #223149}
[data-testid="stMetric"]{padding:16px 18px;background:#131e30;border:1px solid #253750;border-radius:14px}
[data-testid="stMetricLabel"]{color:#97a9c2;font-size:.85rem}
[data-testid="stMetricValue"]{font-size:1.55rem;letter-spacing:-.04em}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:15px}
.stButton button,.stDownloadButton button,.stFormSubmitButton button{border-radius:10px;font-weight:600}
.brand{display:flex;align-items:center;gap:12px;margin-bottom:12px}
.brand-icon{background:linear-gradient(145deg,#36e0bd,#1489a5);color:#08121d;border-radius:13px;width:40px;height:40px;display:grid;place-items:center;font-size:23px;font-weight:800}
.brand-name{font-size:1.17rem;font-weight:800;letter-spacing:.045em;color:#e7eefb}
.brand-name span{color:#31d9b5}
.eyebrow{color:#8ea5bf;font-size:.72rem;text-transform:uppercase;letter-spacing:.12em;font-weight:700}
.hero{background:radial-gradient(ellipse at 100% 0%,#174657 0%,transparent 60%),linear-gradient(125deg,#142338,#101827);border:1px solid #29455b;border-radius:20px;padding:26px 30px;margin-bottom:22px}
.hero h1{font-size:clamp(1.7rem,3vw,2.7rem);line-height:1.1;margin:8px 0;color:#f0f6ff;font-weight:760;letter-spacing:-.05em}
.hero p{margin:0;color:#a8bdd4}
.demo-strip{background:#0e2c2d;border:1px solid #1e655c;border-radius:12px;color:#7ce8cf;padding:11px 16px;font-size:.84rem;font-weight:700;letter-spacing:.045em;margin-bottom:16px}
.replay-title{font-size:1.3rem;font-weight:740;color:#e9f1ff;letter-spacing:-.025em}
[data-testid="stProgressBar"]{border-radius:12px}
[data-testid="stTabs"] button{font-weight:600}
@media(max-width:640px){.block-container{padding:1rem}.hero{padding:20px}.hero h1{font-size:1.75rem}}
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
    st.markdown('<div class="brand"><div class="brand-icon">↗</div><div class="brand-name">AI TRADER <span>PRO</span></div></div>',unsafe_allow_html=True)

def hero(title, description):
    st.markdown(f'<div class="hero"><div class="eyebrow">AI TRADER PRO / Terminal de análise</div><h1>{title}</h1><p>{description}</p></div>',unsafe_allow_html=True)

def logout():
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
    left,center,right=st.columns([1,2,1])
    with center:
        brand()
        hero("Seu terminal de mercado","Acesso privado • Análise técnica educacional")
        t1,t2=st.tabs(["Entrar","Solicitar acesso"])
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
                submit2=st.form_submit_button("Solicitar cadastro",width="stretch")
            if submit2:
                if len(p1)<8 or p1!=p2: st.error("Use pelo menos 8 caracteres e confirme a mesma senha.")
                else:
                    try:
                        create_client(URL,ANON).auth.sign_up({"email":email2.strip(),"password":p1})
                        st.success("Solicitação recebida. Confirme seu e-mail, se solicitado, e aguarde a aprovação.")
                    except Exception: st.error("Não foi possível concluir o cadastro.")
        st.caption("Acesso sujeito à aprovação. Sem conexão com corretoras. • Versão 3.5")
    st.stop()

email=(getattr(user,"email","") or "").lower()
is_admin=bool(email==ADMIN and getattr(user,"email_confirmed_at",None))
def check_access(current_user):
    if not current_user or not getattr(current_user,"email_confirmed_at",None):
        return "pending"
    if (getattr(current_user,"email","") or "").lower()==ADMIN:
        return "admin"
    try:
        return auth.table("profiles").select("status").eq("id",current_user.id).single().execute().data["status"]
    except Exception: return "pending"

access=check_access(user)
with st.sidebar:
    brand()
    st.caption("TERMINAL PRIVADO")
    st.write(email)
    st.caption("Administrador" if is_admin else "Conta pessoal")
    st.button("Sair",on_click=logout,width="stretch")
    st.divider()
if access not in ("admin","approved"):
    st.error("Acesso bloqueado." if access=="blocked" else "Seu cadastro está aguardando aprovação ou confirmação de e-mail.")
    st.stop()
if st.session_state.get("analysis_owner") != str(user.id):
    for k in ("demo_replay", "demo_meta", "monitor_history", "monitor_last_raw", "last_forex_catalog", "monitor_snapshot"):
        st.session_state.pop(k, None)
    st.session_state.analysis_owner = str(user.id)
with st.sidebar:
    pages=["Monitor de mercado","Simulador de opções binárias","Análise CSV","Metodologia"]
    if is_admin: pages.append("Administração")
    page=st.radio("Navegação",pages,label_visibility="collapsed")
    st.divider()
    st.caption("Análise educacional • Simulação sem dinheiro real • Versão 3.5")

def chart(d, title, compact=False,target_zone=None):
    x=d.datetime.dt.tz_convert(BRASIL) if "datetime" in d.columns else d.index
    f=go.Figure()
    f.add_trace(go.Candlestick(x=x,open=d.open,high=d.high,low=d.low,close=d.close,name="Velas fechadas",increasing_line_color="#31d9b5",decreasing_line_color="#fb7185"))
    for name,color in [("EMA 9","#58c8fa"),("EMA 21","#fbbf24"),("Banda superior","#6e809f"),("Banda inferior","#6e809f")]:
        if compact and "Banda" in name: continue
        f.add_trace(go.Scatter(x=x,y=d[name],name=name,mode="lines",line=dict(color=color,width=1.3,dash="dot" if "Banda" in name else "solid")))
    f.update_layout(template="plotly_dark",paper_bgcolor="#131e30",plot_bgcolor="#131e30",height=290 if compact else 470,margin=dict(l=4,r=4,t=40 if compact else 30,b=12),legend=dict(orientation="h",y=1.06 if compact else 1.08,font=dict(size=10 if compact else 12)),xaxis_rangeslider_visible=False,hovermode="x unified",font=dict(color="#a8bdd4"),xaxis=dict(showgrid=False),yaxis=dict(gridcolor="#25354b",side="right",tickformat=".6~g"),title=None)
    if target_zone is not None and "datetime" in d.columns:
        opening,closing,direction=target_zone
        lo,hi=opening.tz_convert(BRASIL),closing.tz_convert(BRASIL)
        color="#31d9b5" if direction=="CALL" else "#fb7185"
        step=hi-lo
        # Highlight the target time window; do not draw or predict its OHLC candle.
        f.add_shape(type="rect",xref="x",yref="paper",x0=lo.isoformat(),x1=hi.isoformat(),y0=0,y1=1,fillcolor=color,opacity=.17,line=dict(color=color,width=1),layer="below")
        f.add_annotation(x=hi.isoformat(),y=.98,xref="x",yref="paper",text="VELA-ALVO · "+direction,xanchor="right",yanchor="top",showarrow=False,font=dict(color=color,size=11),bgcolor="#111c2e",borderpad=4)
        f.update_xaxes(range=[(x.iloc[0]-step*.5).isoformat(),(hi+step*.4).isoformat()])
    st.plotly_chart(f,width="stretch",config={"displaylogo":False})

def detail(d,symbol, minutes, active=True, historic=False, compact=False, live_direction=None,target_zone=None):
    a=d.iloc[-1]
    label,score,votes=assessment(d)
    label=label if active or historic else "AGUARDAR • DADOS ANTIGOS"
    if live_direction is not None: label=LABELS[live_direction]
    if not compact:
        col1,col2,col3,col4=st.columns(4)
        col1.metric("Último fechamento",f"{a.close:.6g}")
        col2.metric("RSI 14",f"{a['RSI 14']:.1f}")
        col3.metric("EMA 9",f"{a['EMA 9']:.6g}")
        col4.metric("EMA 21",f"{a['EMA 21']:.6g}")
    with st.container(border=True):
        st.subheader(symbol+" · "+str(minutes)+" min")
        if "ALTA" in label.upper(): st.success(label)
        elif "BAIXA" in label.upper(): st.error(label)
        else: st.warning(label)
        st.caption(f"Confluência técnica: {score:+d}/4. Não é probabilidade de acerto nem previsão validada." if active or historic else "Leitura atual indisponível: dados antigos.")
        if compact:
            col1,col2=st.columns(2)
            col1.metric("Último fechamento",f"{a.close:.6g}")
            col2.metric("RSI 14",f"{a['RSI 14']:.1f}")
        chart(d.tail(40 if compact else 80) if target_zone is not None else d.tail(60 if compact else 100),symbol,compact=compact,target_zone=target_zone)
        if target_zone is not None: st.caption("Área colorida: intervalo da vela-alvo. Nenhuma cotação futura foi desenhada.")
        with st.expander("Como os indicadores chegaram a essa leitura"):
            for name,v in votes.items(): st.write(f"{name}: "+("alta" if v>0 else "baixa" if v<0 else "neutro"))
        with st.expander("Histórico de indicadores"):
            st.dataframe(d.tail(20),width="stretch")
        if historic:
            h,n=historical_check(d,minutes)
            st.caption(f"Verificação ilustrativa neste histórico: {h}/{n} leituras coincidiram com a direção da vela seguinte (empates e lacunas de horário excluídos quando há datas). Não é validação fora da amostra." if n else "Histórico insuficiente para verificar leituras passadas.")
            st.download_button("Baixar indicadores CSV",d.to_csv(index=False).encode("utf-8"),"analise_ai_trader_pro.csv","text/csv")

@st.cache_data(ttl=60,max_entries=60,show_spinner=False)
def kraken_cached(symbol,minutes):
    requested_at=pd.Timestamp.now(tz="UTC")
    # Freeze which candles were already closed at request time. Never turn a cached partial candle into a closed candle later.
    try: return closed_candles(fetch_market(symbol,minutes,"Kraken"),minutes,requested_at),None
    except ValueError as e: return None,str(e)

@st.cache_resource(show_spinner=False)
def twelve_budget():
    return RequestBudget()

@st.cache_data(ttl=300,max_entries=120,show_spinner=False)
def twelve_cached(symbol,minutes,key):
    budget=twelve_budget()
    budget.reserve()  # on actual cache miss, before contacting the provider
    requested_at=pd.Timestamp.now(tz="UTC")
    try: return closed_candles(fetch_market(symbol,minutes,"Twelve Data",key),minutes,requested_at),None
    except ProviderRateLimit:
        budget.pause()
        raise LocalQuotaWait("Limite informado pela fonte; consultas pausadas por alguns minutos.") from None
    except ValueError as e: return None,str(e)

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

if page=="Monitor de mercado":
    compact=st.toggle("Modo lado a lado",key="compact_monitor",help="Reduz o monitor para uma janela estreita, sem alterar as regras de análise.")
    if compact:
        st.markdown("""<style>
        .block-container{max-width:820px;padding:1rem 1rem 1.5rem!important}
        .hero{padding:14px 16px;margin-bottom:3px;border-radius:13px}
        .hero h1{font-size:1.45rem;margin:4px 0}
        .hero p{font-size:.82rem;line-height:1.35}
        .eyebrow{font-size:.62rem}
        [data-testid="stMetric"]{padding:9px 11px;border-radius:10px}
        [data-testid="stMetricValue"]{font-size:1.18rem}
        [data-testid="stMarkdownContainer"] p{line-height:1.35}
        @media(max-width:480px){.block-container{padding:.6rem!important}}
        </style>""",unsafe_allow_html=True)
        hero("Monitor compacto","Velas fechadas · Acompanhe em uma janela separada.")
        with st.expander("Como dividir a tela no computador"):
            st.markdown("**Windows:** coloque o AI TRADER PRO em uma janela própria do navegador. Pressione Windows + ← nessa janela; depois escolha outra janela para a direita. Feche o menu lateral deste app usando a seta no topo da barra lateral. Mantenha as duas janelas abertas. Este terminal não incorpora sites externos, não acessa sua conta nem executa ordens.")
    else:
        hero("Monitor de mercado","Acompanhe velas fechadas, tendências e a atualidade das cotações.")
    allowed_sources=[]
    if is_admin or SHARE_KRAKEN: allowed_sources.append("Kraken")
    if is_admin or SHARE_TWELVE: allowed_sources.append("Twelve Data")
    if not allowed_sources:
        st.info("O monitor de cotações está reservado ao administrador até obter autorização de exibição a terceiros. O simulador e a análise CSV continuam disponíveis no menu.")
        st.stop()
    with st.expander("Configurações · fonte, ativos e atualização",expanded=not compact):
        if compact:
            c1=c2=c3=st
        else:
            c1,c2,c3=st.columns([1.15,1.4,1])
        source=c1.selectbox("Fonte",allowed_sources,key="monitor_source")
        categories=["Criptomoedas"] if source=="Kraken" else list(CATALOG)
        category=c2.selectbox("Mercado",categories,key="monitor_category_"+source)
        period=c3.selectbox("Temporalidade",list(INTERVALS),index=1,key="monitor_period")
        minutes=INTERVALS[period]
        opts=list(CATALOG[category])
        if source=="Twelve Data" and category=="Forex":
            if not DATA_KEY:
                st.info("Conecte a chave TWELVE_DATA_API_KEY nos Secrets do Streamlit para consultar o catálogo e as cotações.")
                st.stop()
            with st.spinner("Carregando catálogo de moedas..."):
                try:
                    catalog, catalog_error = forex_catalog_cached(DATA_KEY)
                except LocalQuotaWait as exc:
                    # Don't cache the denial; use known catalog if this session loaded it.
                    catalog = st.session_state.get("last_forex_catalog") or [{"symbol": p, "group": "Não confirmado", "base": "", "quote": ""} for p in CATALOG["Forex"]]
                    catalog_error = str(exc)
                else:
                    if not catalog_error: st.session_state.last_forex_catalog = catalog
            opts = [item["symbol"] for item in catalog]
            if catalog_error:
                st.warning(f"Catálogo da fonte indisponível. Exibindo {len(opts)} pares de reserva, sem confirmação de cobertura. Tente novamente mais tarde.")
            else:
                st.success(f"{len(opts)} pares Forex no catálogo da Twelve Data")
            st.caption("Pesquise o símbolo no campo Ativos a acompanhar. O catálogo inclui pares principais, cruzados e exóticos; o plano pode restringir cotações individuais.")
            groups = {"Major": "Principal", "Minor": "Cruzado / secundário", "Exotic": "Exótico"}
            if st.checkbox("Ver lista de todas as paridades de moedas",key="catalog_show"):
                table = pd.DataFrame([{"Par": item["symbol"], "Grupo": groups.get(item["group"], item["group"]), "Moeda base": item["base"], "Moeda cotada": item["quote"]} for item in catalog])
                st.dataframe(table, hide_index=True, width="stretch", height=400)
                st.caption("A listagem é uma referência de símbolos, não uma verificação de mercado aberto ou disponibilidade no plano.")
        if source=="Twelve Data":
            extra=st.text_input("Adicionar símbolo da Twelve Data (opcional)",placeholder="Ex.: GBP/CHF ou IBM").strip().upper()
            if extra:
                if re.fullmatch(r"[A-Z0-9./:_-]{1,30}",extra):
                    if extra not in opts: opts.append(extra)
                else: st.warning("Símbolo inválido. Use letras, números e separadores de ticker.")
        defaults = opts[:1] if source=="Twelve Data" and category=="Forex" else opts[:2]
        symbols=st.multiselect("Ativos a acompanhar",opts,default=defaults,max_selections=MAX_WATCHLIST,key="selection_"+source+"_"+category, placeholder="Digite ou selecione o símbolo da moeda")
        st.caption(f"{len(symbols)}/{min(MAX_WATCHLIST,len(opts))} ativos selecionados nesta categoria. A cobertura depende da fonte e do plano.")
        st.caption("Leituras técnicas descritivas, não sinais garantidos de operação. Opções binárias têm alto risco de perda.")
        st.caption("Kraken: consulta pública de cripto, sem chave." if source=="Kraken" else "Twelve Data: até 20 ativos por categoria, consultados em rodízio. Ouro e petróleo dependem do plano. Espera e dados antigos são identificados no painel.")
        if source=="Twelve Data" and not DATA_KEY:
            st.info("Conecte a chave TWELVE_DATA_API_KEY nos Secrets do Streamlit. A fonte não foi consultada.")
            st.stop()
        if not symbols:
            st.info("Selecione ao menos um ativo.")
            st.stop()
        auto=st.toggle("Atualização automática enquanto esta página estiver aberta",value=False,key="monitor_auto")
        audio=st.checkbox("Som para alertas CALL e PUT",value=False,key="monitor_sound")
        st.caption("CALL (compra): viés de alta; PUT (venda): viés de baixa. Os alertas descrevem a regra técnica e não são instruções de entrada. Sons distintos: ascendente para CALL e descendente para PUT. O navegador pode bloquear o som automático.")
        if source=="Twelve Data":
            st.caption("Cache de 5 minutos por ativo; até 6 novas consultas por minuto no aplicativo, com cota conservadora compartilhada de 720 consultas em 24 horas. A fonte pode impor limites antes disso. Ative a atualização automática para continuar o rodízio; sem ela, use Consultar / atualizar. Não é uma cotação simultânea em tempo real.")
        else:
            st.caption("Cache de 1 minuto por ativo. Preços externos podem divergir de outras plataformas.")
    @st.fragment(run_every=15)
    def monitor():
        current=get_verified_user()
        auth_status=check_access(current)
        if auth_status not in ("admin","approved") or (auth_status!="admin" and not (SHARE_KRAKEN if source=="Kraken" else SHARE_TWELVE)):
            st.error("Acesso ao monitor indisponível."); return
        manual=st.button("Consultar / atualizar",width="content")
        rows=[]
        details={}
        if "monitor_history" not in st.session_state:
            st.session_state.monitor_history={}
        history=st.session_state.monitor_history
        new_readings=[]
        waiting=0
        if "monitor_last_raw" not in st.session_state:
            st.session_state.monitor_last_raw={}
        last_raw=st.session_state.monitor_last_raw
        signature=(source,minutes,tuple(symbols))
        snapshot=st.session_state.get("monitor_snapshot")
        # Even with auto off, expire alert displays periodically without making extra market requests.
        if auto or manual or not snapshot or snapshot["signature"]!=signature:
            fetched=[]
            with st.spinner("Consultando a fonte de mercado..."):
                for symbol in symbols:
                    queued=None
                    cache_key=(source,symbol,minutes)
                    try:
                        raw,err=kraken_cached(symbol,minutes) if source=="Kraken" else twelve_cached(symbol,minutes,DATA_KEY)
                    except LocalQuotaWait as exc:
                        queued=str(exc)
                        raw=last_raw.get(cache_key)
                        err=None
                    else:
                        if raw is not None:
                            last_raw[cache_key]=raw
                            if len(last_raw)>120: del last_raw[next(iter(last_raw))]
                    fetched.append((symbol,raw,err,queued))
            snapshot={"signature":signature,"fetched":fetched,"checked_at":pd.Timestamp.now(tz="UTC")}
            st.session_state.monitor_snapshot=snapshot
        # All network requests finish before deciding whether any reading is still current.
        now=pd.Timestamp.now(tz="UTC")
        for symbol,raw,err,queued in snapshot["fetched"]:
            if queued: waiting+=1
            if raw is None or err:
                rows.append({"Ativo":symbol,"Dados":err or queued or "Sem dados","Leitura":"NA FILA" if queued else "AGUARDAR · INDISPONÍVEL","Leitura registrada (Brasília)":"—","Abertura da vela alvo (Brasília)":"—","Fim da vela alvo (Brasília)":"—","Atraso após abertura":"—","Última vela (Brasília)":"—","Confluência":"—","Ordem técnica":-1})
                continue
            try:
                closed=closed_candles(raw,minutes,now)
                d=indicators(closed)
                _,score,_=assessment(d)
                last_start=d.datetime.iloc[-1]
                reading_now=pd.Timestamp.now(tz="UTC")
                direction,expiry=alert_direction(score,last_start,minutes,reading_now,queued=bool(queued))
                active=expiry is not None
                target=last_start+pd.Timedelta(minutes=minutes)
                stamp=target.tz_convert(BRASIL)
                if monitor_observe(history,source,symbol,minutes,closed,score if direction!="AGUARDAR" else 0,reading_now):
                    new_readings.append((symbol,direction))
                record=history.get((source,symbol,minutes,target))
                # If the provider revises the candle, do not present a contradictory alert as the original reading.
                if record and direction!="AGUARDAR" and direction!=record["Leitura"]:
                    direction="AGUARDAR"
                timing=target_timing(target,expiry,record["Registro UTC"],reading_now) if direction!="AGUARDAR" and record else None
                if direction!="AGUARDAR" and not timing: direction="AGUARDAR"
                state="Dados recentes da fonte" if active else "Vela desatualizada / aguarde nova consulta"
                if queued: state="Aguardando atualização do fornecedor"
                rows.append({"Ativo":symbol,"Ordem técnica":abs(score) if active else -1,"Dados":state,"Leitura":LABELS[direction],"Leitura registrada (Brasília)":timing["recorded"] if timing else "—","Abertura da vela alvo (Brasília)":timing["opening"] if timing else "—","Fim da vela alvo (Brasília)":timing["closing"] if timing else "—","Atraso após abertura":timing["delay"] if timing else "—","Última vela (Brasília)":stamp.strftime("%d/%m %H:%M"),"Confluência":f"{score:+d}/4" if active else "—"})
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
        new_readings=[(asset,direction) for asset,direction in new_readings if asset in details and details[asset][2]==direction]
        st.caption("Última verificação de consultas: "+snapshot["checked_at"].tz_convert(BRASIL).strftime("%H:%M:%S")+" · Painel: "+now.tz_convert(BRASIL).strftime("%H:%M:%S")+" · Fonte: "+source)
        if waiting:
            st.info(f"{waiting} de {len(symbols)} ativos aguardam nova consulta. Nenhum alerta direcional é emitido para esses ativos enquanto estiverem na fila.")
        if new_readings:
            st.info("Novos alertas técnicos: " + ", ".join(f"{symbol}: {direc}" for symbol,direc in new_readings))
            if audio:
                types={direc for _,direc in new_readings}
                st.audio(alert_wav(next(iter(types)) if len(types)==1 else "MIXED"),format="audio/wav",autoplay=True)
        ranking=pd.DataFrame(rows).sort_values("Ordem técnica",ascending=False).drop(columns="Ordem técnica")
        st.markdown("**Alertas de direção e identificação da vela-alvo**")
        st.caption("Leitura dos indicadores sobre a próxima vela do fornecedor. Não é ordem de compra/venda, não confirma mercado aberto nem preço da corretora. Abertura e fechamento são os horários teóricos da vela na fonte. O atraso informa quando a leitura apareceu depois da abertura; não é um horário recomendado de entrada.")
        active_rows=[row for row in ranking.to_dict("records") if row["Leitura"] in (LABELS["CALL"],LABELS["PUT"])]
        # Compact mode always shows all selected assets; desktop uses prominent cards for current alerts and the full table.
        card_rows=ranking.to_dict("records") if compact else active_rows
        if not active_rows and not compact:
            st.warning("AGUARDAR · Nenhum alerta direcional atual nos ativos selecionados.")
        if compact:
            st.caption(f"{source} · M{minutes} · Atualização {'automática' if auto else 'manual'}")
        for i in range(0,len(card_rows),1 if compact else 3):
            group=card_rows[i:i+(1 if compact else 3)]
            cols=[st] if compact else st.columns(len(group))
            for slot,row in zip(cols,group):
                with slot.container(border=True):
                    st.markdown(f"**{row['Ativo']} · M{minutes}**")
                    if row["Leitura"]==LABELS["CALL"]: st.success(row["Leitura"])
                    elif row["Leitura"]==LABELS["PUT"]: st.error(row["Leitura"])
                    else: st.warning(row["Leitura"])
                    if row["Fim da vela alvo (Brasília)"]!="—":
                        st.markdown("**Vela-alvo (Brasília)**")
                        st.write("Abre: "+row["Abertura da vela alvo (Brasília)"])
                        st.write("Fecha: "+row["Fim da vela alvo (Brasília)"])
                        st.caption("Alerta registrado: "+row["Leitura registrada (Brasília)"]+" · "+row["Atraso após abertura"]+" após abertura.")
                    st.caption(str(row["Dados"])+" · Confluência "+str(row["Confluência"]))
        if not compact:
            st.markdown("**Todos os ativos selecionados**")
            st.dataframe(ranking,hide_index=True,width="stretch")
        if details:
            selected=st.selectbox("Ver gráfico do ativo",list(details),key="detail_"+source+"_"+category)
            d,active,direction,expiry=details[selected]
            if not active: st.warning("Leitura indisponível para a vela atual: dados antigos ou na fila de atualização.")
            else:
                remaining=max(0,int((expiry-now).total_seconds()))
                st.caption(f"Fim teórico da próxima vela na fonte: {expiry.tz_convert(BRASIL).strftime('%H:%M:%S')} (Brasília) · {remaining//60:02d}:{remaining%60:02d} restantes na verificação do painel.")
            zone=(expiry-pd.Timedelta(minutes=minutes),expiry,direction) if active and direction in ("CALL","PUT") else None
            detail(d,selected,minutes,active,compact=compact,live_direction=direction,target_zone=zone)
        with st.expander("Histórico de leituras observadas nesta sessão",expanded=not compact):
            records=[{k:v for k,v in item.items() if k!="target"} for item in history.values() if item["Fonte"]==source]
            h,n=rate(records)
            a,b,c=st.columns(3)
            a.metric("Acertos observados",f"{h}/{n}")
            b.metric("Taxa observada",f"{100*h/n:.1f}%" if n else "—")
            c.metric("Pendentes",sum(r["Avaliação"]=="Pendente" for r in records))
            st.caption("Compara a direção da vela seguinte exata (abertura × fechamento) com a leitura registrada antes do encerramento dessa vela; exclui empates e dados faltantes. Não simula preço de entrada, retorno ou acurácia futura. Atualize os mesmos ativos/períodos para obter resultados. Mantém até 1.500 registros na sessão; exporte antes de sair.")
            if records:
                history_frame=pd.DataFrame(records[::-1])
                st.dataframe(history_frame,hide_index=True,width="stretch")
                st.download_button("Exportar histórico de leituras",history_frame.to_csv(index=False).encode("utf-8"),"leituras_monitor.csv","text/csv",key="monitor_export")
            else: st.info("Nenhuma leitura direcional registrada ainda. Aguarde novas velas e mantenha a página aberta.")
    monitor()

elif page=="Simulador de opções binárias":
    hero("Terminal de demonstração","Pratique a leitura da próxima vela sem utilizar dinheiro real.")
    st.markdown('<div class="demo-strip">● &nbsp; MODO DEMONSTRAÇÃO &nbsp; · &nbsp; SEM CORRETORA &nbsp; · &nbsp; PONTOS FICTÍCIOS</div>',unsafe_allow_html=True)
    with st.expander("Configurar uma nova sessão",expanded="demo_replay" not in st.session_state):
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
        if st.button("Iniciar nova demonstração" if "demo_replay" not in st.session_state else "Reiniciar demonstração (apagar histórico)",type="primary",key="demo_start"):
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
        st.info("Selecione a origem das velas e clique em Iniciar nova demonstração. O cenário sintético não precisa de API nem de chave.")
        st.stop()
    replay=st.session_state.demo_replay
    mode,symbol,minutes=st.session_state.demo_meta
    d=visible(replay)
    h,n=rate(replay["trades"],"Resultado")
    a,b,c,d0=st.columns(4)
    a.metric("Saldo fictício (pts)",f"{replay['balance']:,.2f}")
    b.metric("Escolhas concluídas",len(replay["trades"]))
    c.metric("Acertos das escolhas",f"{h}/{n}")
    d0.metric("Variação fictícia",f"{replay['balance']+(replay['pending']['stake'] if replay['pending'] else 0)-INITIAL_BALANCE:+,.2f} pts")
    remaining=len(replay["data"])-replay["cursor"]
    st.progress(replay["cursor"]/len(replay["data"]),text=f"{remaining} velas ainda ocultas · avance uma vela por vez")
    left,right=st.columns([2.4,1],gap="medium")
    with left:
        st.subheader(f"{symbol} · M{minutes} · {mode}")
        if mode=="Cenário sintético": st.caption("Gráfico de índice artificial, não preço de mercado. O rótulo da paridade é apenas ilustrativo.")
        chart(d.tail(100),symbol)
    with right:
        label,score,_=assessment(d)
        with st.container(border=True):
            st.markdown("**Leitura da regra técnica**")
            if not remaining: st.info("Exercício concluído · nenhuma vela seguinte.")
            elif replay["pending"]: st.info("Escolha fictícia registrada; avance a vela.")
            elif score>=3: st.success("COMPRA AGORA (CALL) · SIMULAÇÃO")
            elif score<=-3: st.error("VENDA AGORA (PUT) · SIMULAÇÃO")
            else: st.warning("AGUARDAR")
            st.caption(f"Confluência: {score:+d}/4 · Não é probabilidade")
            st.divider()
            st.markdown("**Escolha para a próxima vela**")
            if remaining:
                st.info(f"Vela-alvo nº {replay['cursor']+1} · ainda oculta. Sua escolha fictícia é registrada antes de revelar a abertura e o fechamento.")
            st.caption("O resultado compara a abertura e o fechamento da vela seguinte. Ganho fictício de 80% se acertar, perda do valor se errar e devolução se empatar.")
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

elif page=="Análise CSV":
    hero("Análise de histórico","Importe suas próprias velas para estudar indicadores e confluência.")
    c1,c2,c3=st.columns(3)
    group=c1.selectbox("Mercado",list(CATALOG)+["Outro"])
    symbol=c2.selectbox("Ativo",CATALOG[group]) if group in CATALOG else c2.text_input("Ativo","Outro")
    minutes=INTERVALS[c3.selectbox("Temporalidade",list(INTERVALS),index=1)]
    uploaded=st.file_uploader("Carregar histórico OHLC (até 5 MB)",type=["csv"])
    st.caption("Colunas open, high, low, close; mínimo 35 velas fechadas, antigas primeiro se não houver horário. Horários sem fuso serão interpretados como UTC. Use somente dados cuja licença autorize esse uso.")
    if uploaded:
        if uploaded.size>5_000_000:
            st.error("Arquivo acima de 5 MB. Reduza a quantidade de velas antes de importar.")
            st.stop()
        try:
            raw=pd.read_csv(uploaded,sep=None,engine="python")
            d=indicators(raw)
            st.caption(f"{len(d)} velas válidas • Dados históricos, não cotações atuais.")
            detail(d,symbol,minutes,historic=True)
        except Exception as e: st.error("Não foi possível analisar o CSV. Confira o separador, colunas, horários e quantidade de velas.")
    else:
        with st.container(border=True):
            st.info("Adicione um CSV para visualizar seu gráfico e indicadores.")

elif page=="Administração" and is_admin:
    hero("Administração","Gerencie quem tem permissão para acessar o terminal.")
    try:
        db=create_client(URL,SERVICE)
        rows=db.table("profiles").select("id,email,status,created_at").order("created_at",desc=True).execute().data or []
        a,b,c=st.columns(3)
        a.metric("Cadastros",len(rows))
        b.metric("Pendentes",sum(r["status"]=="pending" and r["email"].lower()!=ADMIN for r in rows))
        c.metric("Aprovados",sum(r["status"]=="approved" and r["email"].lower()!=ADMIN for r in rows))
        for row in rows:
            with st.container(border=True):
                x,y,z=st.columns([3,1.4,1.3])
                x.write(row["email"])
                if row["email"].lower()==ADMIN: y.caption("Administrador"); z.caption("Acesso principal")
                else:
                    y.write({"pending":"Pendente","approved":"Aprovado","blocked":"Bloqueado"}.get(row["status"],row["status"]))
                    new="blocked" if row["status"]=="approved" else "approved"
                    if z.button("Bloquear" if new=="blocked" else "Aprovar",key="admin_"+row["id"],width="stretch"):
                        if check_access(get_verified_user())!="admin": st.error("Não autorizado."); st.stop()
                        db.table("profiles").update({"status":new}).eq("id",row["id"]).execute()
                        st.rerun()
        if not rows: st.info("Nenhum cadastro encontrado.")
    except Exception: st.error("Não foi possível listar ou alterar usuários. Confira permissões no Supabase.")

else:
    hero("Metodologia","Entenda os indicadores e os limites de cada leitura.")
    st.markdown("""**EMA 9 e 21:** relação entre tendências de curto e médio prazo.

**MACD:** compara a diferença entre médias exponenciais com sua linha de sinal.

**RSI 14:** mede a força relativa dos movimentos recentes.

**Bandas de Bollinger:** mostram dispersão do preço em torno da média.

A leitura soma quatro critérios com pesos iguais. Não é ChatGPT, não é um modelo treinado, não calcula confiança probabilística e não prevê com certeza a próxima vela. Dados antigos ou indisponíveis não geram leituras atuais. O app não executa operações reais nem acessa contas de corretoras. O simulador trabalha com pontos fictícios, cenários sintéticos ou CSVs históricos próprios.""")
    st.warning("Opções binárias envolvem risco elevado de perda. Use este terminal apenas para estudo e testes em demonstração.")
    st.caption("Fonte de dados: Kraken ou Twelve Data, conforme seleção e direitos de acesso.")
st.divider()
st.caption("AI TRADER PRO · Ferramenta educacional independente. Não afiliado a Bullex, Kraken, Twelve Data ou OpenAI.")

import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from supabase import create_client
from market import CATALOG, KRAKEN, INTERVALS, fetch_market, fetch_forex_catalog, closed_candles, freshness, indicators, assessment, historical_check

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
                submit=st.form_submit_button("Entrar",type="primary",use_container_width=True)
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
                submit2=st.form_submit_button("Solicitar cadastro",use_container_width=True)
            if submit2:
                if len(p1)<8 or p1!=p2: st.error("Use pelo menos 8 caracteres e confirme a mesma senha.")
                else:
                    try:
                        create_client(URL,ANON).auth.sign_up({"email":email2.strip(),"password":p1})
                        st.success("Solicitação recebida. Confirme seu e-mail, se solicitado, e aguarde a aprovação.")
                    except Exception: st.error("Não foi possível concluir o cadastro.")
        st.caption("Acesso sujeito à aprovação. Não há conexão com sua corretora.")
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
    st.button("Sair",on_click=logout,use_container_width=True)
    st.divider()
if access not in ("admin","approved"):
    st.error("Acesso bloqueado." if access=="blocked" else "Seu cadastro está aguardando aprovação ou confirmação de e-mail.")
    st.stop()
with st.sidebar:
    pages=["Monitor de mercado","Análise CSV","Metodologia"]
    if is_admin: pages.append("Administração")
    page=st.radio("Navegação",pages,label_visibility="collapsed")
    st.divider()
    st.caption("Análise educacional • Sem execução de operações • Versão 2.1")

def chart(d, title):
    x=d.datetime.dt.tz_convert(BRASIL) if "datetime" in d.columns else d.index
    f=go.Figure()
    f.add_trace(go.Candlestick(x=x,open=d.open,high=d.high,low=d.low,close=d.close,name="Velas fechadas",increasing_line_color="#31d9b5",decreasing_line_color="#fb7185"))
    for name,color in [("EMA 9","#58c8fa"),("EMA 21","#fbbf24"),("Banda superior","#6e809f"),("Banda inferior","#6e809f")]:
        f.add_trace(go.Scatter(x=x,y=d[name],name=name,mode="lines",line=dict(color=color,width=1.3,dash="dot" if "Banda" in name else "solid")))
    f.update_layout(template="plotly_dark",paper_bgcolor="#131e30",plot_bgcolor="#131e30",height=470,margin=dict(l=8,r=8,t=30,b=12),legend=dict(orientation="h",y=1.08),xaxis_rangeslider_visible=False,hovermode="x unified",font=dict(color="#a8bdd4"),xaxis=dict(showgrid=False),yaxis=dict(gridcolor="#25354b",side="right",tickformat=".6~g"),title=None)
    st.plotly_chart(f,use_container_width=True,config={"displaylogo":False})

def detail(d,symbol, minutes, active=True, historic=False):
    a=d.iloc[-1]
    label,score,votes=assessment(d)
    label=label if active or historic else "AGUARDAR • DADOS ANTIGOS"
    col1,col2,col3,col4=st.columns(4)
    col1.metric("Último fechamento",f"{a.close:.6g}")
    col2.metric("RSI 14",f"{a['RSI 14']:.1f}")
    col3.metric("EMA 9",f"{a['EMA 9']:.6g}")
    col4.metric("EMA 21",f"{a['EMA 21']:.6g}")
    with st.container(border=True):
        st.subheader(symbol+" · "+str(minutes)+" min")
        if "ALTA" in label: st.success(label)
        elif "BAIXA" in label: st.error(label)
        else: st.warning(label)
        st.caption(f"Confluência técnica: {score:+d}/4. Não é probabilidade de acerto nem previsão validada.")
        chart(d.tail(100),symbol)
        with st.expander("Como os indicadores chegaram a essa leitura"):
            for name,v in votes.items(): st.write(f"{name}: "+("alta" if v>0 else "baixa" if v<0 else "neutro"))
        with st.expander("Histórico de indicadores"):
            st.dataframe(d.tail(20),use_container_width=True)
        if historic:
            h,n=historical_check(d)
            st.caption(f"Verificação ilustrativa neste histórico: {h}/{n} leituras coincidiram com a direção da vela seguinte (empates excluídos). Não é validação fora da amostra." if n else "Histórico insuficiente para verificar leituras passadas.")
            st.download_button("Baixar indicadores CSV",d.to_csv(index=False).encode("utf-8"),"analise_ai_trader_pro.csv","text/csv")

@st.cache_data(ttl=60,max_entries=60,show_spinner=False)
def kraken_cached(symbol,minutes):
    try: return fetch_market(symbol,minutes,"Kraken"),None
    except ValueError as e: return None,str(e)

@st.cache_data(ttl=300,max_entries=100,show_spinner=False)
def twelve_cached(symbol,minutes,key):
    try: return fetch_market(symbol,minutes,"Twelve Data",key),None
    except ValueError as e: return None,str(e)

@st.cache_data(ttl=3600,max_entries=8,show_spinner=False)
def forex_catalog_cached(key):
    try:
        return fetch_forex_catalog(key), None
    except ValueError as exc:
        # Short-lived fallback avoids repeatedly hitting a failing API.
        return [{"symbol": p, "group": "Não confirmado", "base": "", "quote": ""} for p in CATALOG["Forex"]], str(exc)

if page=="Monitor de mercado":
    hero("Monitor de mercado","Acompanhe velas fechadas, tendências e a atualidade das cotações.")
    allowed_sources=[]
    if is_admin or SHARE_KRAKEN: allowed_sources.append("Kraken")
    if is_admin or SHARE_TWELVE: allowed_sources.append("Twelve Data")
    if not allowed_sources:
        st.info("O monitor de cotações está reservado ao administrador até obter autorização de exibição a terceiros. A análise CSV continua disponível.")
        st.stop()
    c1,c2,c3=st.columns([1.15,1.4,1])
    source=c1.selectbox("Fonte",allowed_sources)
    categories=["Criptomoedas"] if source=="Kraken" else list(CATALOG)
    category=c2.selectbox("Mercado",categories)
    period=c3.selectbox("Temporalidade",list(INTERVALS),index=1)
    minutes=INTERVALS[period]
    opts=list(CATALOG[category])
    if source=="Twelve Data" and category=="Forex":
        if not DATA_KEY:
            st.info("Conecte a chave TWELVE_DATA_API_KEY nos Secrets do Streamlit para consultar o catálogo e as cotações.")
            st.stop()
        with st.spinner("Carregando catálogo de moedas..."):
            catalog, catalog_error = forex_catalog_cached(DATA_KEY)
        opts = [item["symbol"] for item in catalog]
        if catalog_error:
            st.warning(f"Catálogo da fonte indisponível. Exibindo {len(opts)} pares de reserva, sem confirmação de cobertura. Tente novamente mais tarde.")
        else:
            st.success(f"{len(opts)} pares Forex no catálogo da Twelve Data")
        st.caption("Pesquise o símbolo no campo Ativos a acompanhar. O catálogo inclui pares principais, cruzados e exóticos; o plano pode restringir cotações individuais.")
        groups = {"Major": "Principal", "Minor": "Cruzado / secundário", "Exotic": "Exótico"}
        with st.expander("Ver lista de todas as paridades de moedas"):
            table = pd.DataFrame([{"Par": item["symbol"], "Grupo": groups.get(item["group"], item["group"]), "Moeda base": item["base"], "Moeda cotada": item["quote"]} for item in catalog])
            st.dataframe(table, hide_index=True, use_container_width=True, height=400)
            st.caption("A listagem é uma referência de símbolos, não uma verificação de mercado aberto ou disponibilidade no plano.")
    if source=="Twelve Data":
        extra=st.text_input("Adicionar símbolo da Twelve Data (opcional)",placeholder="Ex.: GBP/CHF ou IBM").strip().upper()
        if extra:
            if re.fullmatch(r"[A-Z0-9./:_-]{1,30}",extra):
                if extra not in opts: opts.append(extra)
            else: st.warning("Símbolo inválido. Use letras, números e separadores de ticker.")
    defaults = opts[:1] if source=="Twelve Data" and category=="Forex" else opts[:2]
    symbols=st.multiselect("Ativos a acompanhar",opts,default=defaults,max_selections=3 if source=="Kraken" else 2,key="selection_"+source+"_"+category, placeholder="Digite ou selecione o símbolo da moeda")
    st.caption("Leituras técnicas descritivas, não sinais garantidos de operação. Opções binárias têm alto risco de perda.")
    st.caption("Kraken: consulta pública de cripto, sem chave." if source=="Kraken" else "Twelve Data: máximo de 2 ativos por leitura; ouro e petróleo dependem do plano. Limite de consultas do fornecedor se aplica.")
    if source=="Twelve Data" and not DATA_KEY:
        st.info("Conecte a chave TWELVE_DATA_API_KEY nos Secrets do Streamlit. A fonte não foi consultada.")
        st.stop()
    if not symbols:
        st.info("Selecione ao menos um ativo.")
        st.stop()
    auto=st.toggle("Atualização automática enquanto esta página estiver aberta",value=False)
    refresh_seconds=60 if source=="Kraken" else 300
    st.caption(f"Consulta a cada {refresh_seconds//60} min no modo automático; o botão respeita esse intervalo para economizar consultas. Preços externos podem divergir da Bullex.")
    @st.fragment(run_every=30 if auto else None)
    def monitor():
        current=get_verified_user()
        auth_status=check_access(current)
        if auth_status not in ("admin","approved") or (auth_status!="admin" and not (SHARE_KRAKEN if source=="Kraken" else SHARE_TWELVE)):
            st.error("Acesso ao monitor indisponível."); return
        st.button("Consultar / atualizar",use_container_width=False)
        rows=[]
        details={}
        now=pd.Timestamp.now(tz="UTC")
        with st.spinner("Consultando a fonte de mercado..."):
            for symbol in symbols:
                raw,err=kraken_cached(symbol,minutes) if source=="Kraken" else twelve_cached(symbol,minutes,DATA_KEY)
                if err:
                    rows.append({"Ativo":symbol,"Dados":err,"Leitura":"Indisponível","Última vela (Brasília)":"—"})
                    continue
                try:
                    closed=closed_candles(raw,minutes,now)
                    d=indicators(closed)
                    active,age=freshness(closed,minutes,now)
                    label,score,_=assessment(d)
                    stamp=(d.datetime.iloc[-1]+pd.Timedelta(minutes=minutes)).tz_convert(BRASIL)
                    rows.append({"Ativo":symbol,"Dados":"Recentes" if active else "Antigos / sessão possivelmente fechada","Leitura":label if active else "AGUARDAR","Última vela (Brasília)":stamp.strftime("%d/%m %H:%M"),"Confluência":f"{score:+d}/4" if active else "—"})
                    details[symbol]=(d,active)
                except ValueError as e:
                    rows.append({"Ativo":symbol,"Dados":str(e),"Leitura":"Indisponível","Última vela (Brasília)":"—"})
        st.caption("Painel atualizado em "+datetime.now(BRASIL).strftime("%d/%m/%Y %H:%M:%S")+" • Fonte: "+source)
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
        if details:
            selected=st.selectbox("Ver gráfico do ativo",list(details),key="detail_"+source+"_"+category)
            d,active=details[selected]
            if not active: st.warning("A última vela fechada está antiga. O mercado pode estar fechado ou a cotação atrasada; não há leitura atual.")
            else:
                st.caption("Dados recentes, não confirmação oficial de mercado aberto. Leitura baseada somente em velas já fechadas.")
                next_close=now.floor(f"{minutes}min")+pd.Timedelta(minutes=minutes)
                remaining=max(0,int((next_close-now).total_seconds()))
                st.caption(f"Próximo limite teórico da vela: {next_close.tz_convert(BRASIL).strftime('%H:%M')} (Brasília) · {remaining//60:02d}:{remaining%60:02d} restantes no momento desta atualização.")
            detail(d,selected,minutes,active)
    monitor()

elif page=="Análise CSV":
    hero("Análise de histórico","Importe suas próprias velas para estudar indicadores e confluência.")
    c1,c2,c3=st.columns(3)
    group=c1.selectbox("Mercado",list(CATALOG)+["Outro"])
    symbol=c2.selectbox("Ativo",CATALOG[group]) if group in CATALOG else c2.text_input("Ativo","Outro")
    minutes=INTERVALS[c3.selectbox("Temporalidade",list(INTERVALS),index=1)]
    uploaded=st.file_uploader("Carregar histórico OHLC",type=["csv"])
    st.caption("Colunas open, high, low, close; mínimo 35 velas fechadas, antigas primeiro se não houver horário. Horários sem fuso serão interpretados como UTC. Use somente dados cuja licença autorize esse uso.")
    if uploaded:
        try:
            raw=pd.read_csv(uploaded,sep=None,engine="python")
            d=indicators(raw)
            st.caption(f"{len(d)} velas válidas • Dados históricos, não cotações atuais.")
            detail(d,symbol,minutes,historic=True)
        except Exception as e: st.error("Não foi possível analisar o CSV. Confira o separador, colunas e a quantidade de velas.")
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
                    if z.button("Bloquear" if new=="blocked" else "Aprovar",key="admin_"+row["id"],use_container_width=True):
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

A leitura soma quatro critérios com pesos iguais. Não é ChatGPT, não é um modelo treinado, não calcula confiança probabilística e não prevê com certeza a próxima vela. Dados antigos ou indisponíveis não geram leituras atuais. O app não realiza operações nem acessa contas de corretoras.""")
    st.warning("Opções binárias envolvem risco elevado de perda. Use este terminal apenas para estudo e testes em demonstração.")
    st.caption("Fonte de dados: Kraken ou Twelve Data, conforme seleção e direitos de acesso.")
st.divider()
st.caption("AI TRADER PRO · Ferramenta educacional independente. Não afiliado a Bullex, Kraken, Twelve Data ou OpenAI.")

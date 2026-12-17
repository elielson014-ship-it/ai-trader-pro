import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

st.set_page_config(page_title="AI TRADER PRO", page_icon="📈", layout="wide")
st.markdown("""
<style>
.stApp {background:#0b1020;color:#eef2ff}
[data-testid="stMetric"] {background:#151d32;padding:14px;border-radius:12px}
h1,h2,h3 {color:#e8eefc}
</style>
""", unsafe_allow_html=True)

st.title("📈 AI TRADER PRO")
st.caption("Analisador educacional de mercado • Versão 1.0")
st.warning("Ferramenta educacional, não é recomendação financeira. Opções binárias envolvem alto risco de perda. Nenhum indicador prevê com certeza a próxima vela. Não conecte sua conta da corretora nem compartilhe senhas.")

with st.sidebar:
    st.header("Configurações")
    asset = st.selectbox("Ativo", ["EUR/USD", "GBP/USD", "USD/JPY", "Outro"])
    timeframe = st.selectbox("Temporalidade do gráfico", ["1 minuto", "5 minutos", "15 minutos", "1 hora"])
    st.markdown("---")
    st.caption("Envie um CSV com colunas: open, high, low, close. Os dados devem estar em ordem cronológica, do mais antigo ao mais recente.")

st.subheader("1. Insira os dados do gráfico")
uploaded = st.file_uploader("Carregar histórico em CSV", type=["csv"])
st.caption("Não há cotação ao vivo nesta primeira versão. Use um histórico exportado da sua plataforma. Não use dados inventados para tomar decisões.")

def indicators(df):
    d = df.copy()
    for c in ["open","high","low","close"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["open","high","low","close"]).reset_index(drop=True)
    if len(d) < 30:
        raise ValueError("Envie pelo menos 30 velas válidas para calcular os indicadores.")
    d["EMA 9"] = d.close.ewm(span=9, adjust=False).mean()
    d["EMA 21"] = d.close.ewm(span=21, adjust=False).mean()
    delta = d.close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    d["RSI 14"] = (100 - 100/(1+rs)).fillna(50)
    fast = d.close.ewm(span=12, adjust=False).mean()
    slow = d.close.ewm(span=26, adjust=False).mean()
    d["MACD"] = fast - slow
    d["Sinal MACD"] = d["MACD"].ewm(span=9, adjust=False).mean()
    mid = d.close.rolling(20).mean()
    std = d.close.rolling(20).std()
    d["Banda superior"] = mid + 2*std
    d["Banda inferior"] = mid - 2*std
    return d

if uploaded:
    try:
        raw = pd.read_csv(uploaded)
        raw.columns = [str(c).strip().lower() for c in raw.columns]
        missing = [c for c in ["open","high","low","close"] if c not in raw.columns]
        if missing:
            st.error("Colunas ausentes: " + ", ".join(missing) + ". O CSV precisa ter open, high, low e close.")
        else:
            d = indicators(raw)
            st.success(f"{len(d)} velas carregadas para {asset} ({timeframe}).")
            last = d.iloc[-1]
            prev = d.iloc[-2]
            score = 0
            score += 1 if last["EMA 9"] > last["EMA 21"] else -1
            score += 1 if last["MACD"] > last["Sinal MACD"] else -1
            score += 1 if last["RSI 14"] > 50 else -1
            score += 1 if last.close > prev.close else -1
            if score >= 3:
                signal, color, explanation = "VIÉS DE ALTA", "green", "A maioria dos critérios técnicos selecionados aponta alta."
            elif score <= -3:
                signal, color, explanation = "VIÉS DE BAIXA", "red", "A maioria dos critérios técnicos selecionados aponta baixa."
            else:
                signal, color, explanation = "SEM CONFLUÊNCIA", "orange", "Os critérios estão mistos. Aguardar confirmação pode ser mais prudente."
            st.subheader("2. Resultado da análise técnica")
            a,b,c,dcol = st.columns(4)
            a.metric("Último fechamento", f"{last.close:.5f}")
            b.metric("RSI (14)", f"{last['RSI 14']:.1f}")
            c.metric("EMA 9", f"{last['EMA 9']:.5f}")
            dcol.metric("EMA 21", f"{last['EMA 21']:.5f}")
            st.markdown(f"### :{color}[{signal}]")
            st.write(explanation)
            st.caption(f"Pontuação heurística: {score:+d}/4. Isto é uma regra simples, não um modelo preditivo nem uma probabilidade de acerto.")
            fig = go.Figure()
            x = d.index
            fig.add_trace(go.Candlestick(x=x, open=d.open, high=d.high, low=d.low, close=d.close, name="Preço"))
            fig.add_trace(go.Scatter(x=x, y=d["EMA 9"], name="EMA 9"))
            fig.add_trace(go.Scatter(x=x, y=d["EMA 21"], name="EMA 21"))
            fig.add_trace(go.Scatter(x=x, y=d["Banda superior"], name="Bollinger superior", line=dict(dash="dot")))
            fig.add_trace(go.Scatter(x=x, y=d["Banda inferior"], name="Bollinger inferior", line=dict(dash="dot")))
            fig.update_layout(template="plotly_dark", height=560, xaxis_rangeslider_visible=False, title=f"{asset} • {timeframe}")
            st.plotly_chart(fig, use_container_width=True)
            st.subheader("3. Histórico recente de indicadores")
            st.dataframe(d[["open","high","low","close","EMA 9","EMA 21","RSI 14","MACD","Sinal MACD"]].tail(15), use_container_width=True)
            st.download_button("Baixar análise em CSV", d.to_csv(index=False).encode("utf-8"), "analise_ai_trader_pro.csv", "text/csv")
    except Exception as e:
        st.error(f"Não foi possível analisar o arquivo: {e}")
else:
    st.info("Para começar, carregue um arquivo CSV exportado com pelo menos 30 velas. A análise só será exibida depois que dados reais forem enviados.")
    st.markdown("**Formato esperado do CSV**")
    st.code("open,high,low,close\n1.0820,1.0830,1.0815,1.0825\n...", language="csv")

st.markdown("---")
st.caption("AI TRADER PRO • Projeto independente. Não afiliado à Bullex, OpenAI ou qualquer corretora. Resultados passados não garantem resultados futuros.")

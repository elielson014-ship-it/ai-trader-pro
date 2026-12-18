"""Camera / screenshot analysis for V.E.R.A IA Mobile.
Images are snapshots, not a real-time market feed.
"""
import base64
import json
import os
from urllib.request import Request, urlopen
import streamlit as st

def show_camera_analysis():
    st.title("📱 V.E.R.A IA Mobile · Análise por foto")
    st.caption("Fotografe um gráfico ou envie uma captura de tela. A análise representa somente o instante fotografado.")
    asset=st.text_input("Ativo",value="EUR/USD",key="mobile_asset")
    period=st.selectbox("Período da vela",["1 minuto","5 minutos","15 minutos","1 hora"],index=1,key="mobile_period")
    camera=st.camera_input("Tirar foto do gráfico",key="mobile_camera")
    uploaded=st.file_uploader("Ou escolher imagem da galeria",type=["jpg","jpeg","png","webp"],key="mobile_upload")
    photo=camera if camera is not None else uploaded
    if photo is None:
        st.info("Aguardando imagem do gráfico.")
        return
    raw=photo.getvalue()
    if len(raw)>6*1024*1024:
        st.error("Imagem muito grande. Envie uma foto de até 6 MB.")
        return
    st.image(raw,caption="Imagem para análise",use_container_width=True)
    st.warning("Uma foto não comprova cotação atual nem permite prever com segurança a próxima vela. A recomendação padrão é AGUARDAR quando houver incerteza.")
    if not st.button("Analisar imagem",type="primary",key="mobile_analyze"):
        return
    try:
        key=st.secrets.get("OPENAI_API_KEY","") or os.environ.get("OPENAI_API_KEY","")
    except Exception:
        key=os.environ.get("OPENAI_API_KEY","")
    if not key:
        st.error("Configure OPENAI_API_KEY nos Secrets do Streamlit para ativar a análise de imagens.")
        return
    mime="image/png" if photo.type=="image/png" else "image/webp" if photo.type=="image/webp" else "image/jpeg"
    data_url="data:"+mime+";base64,"+base64.b64encode(raw).decode("ascii")
    instruction=("Analise a imagem de um gráfico financeiro em português brasileiro. "
        "Ativo informado: "+asset+"; período informado: "+period+". "
        "Não invente preços, horários, candles ou indicadores ilegíveis. "
        "Avalie tendência, suporte/resistência, rejeição, rompimento, LTA/LTB, "
        "padrões de candle e conceitos de comando/força/taxa dividida quando VISÍVEIS. "
        "Dê uma leitura educativa COMPRA, VENDA ou AGUARDAR; prefira AGUARDAR "
        "se a imagem estiver ambígua, desatualizada ou sem confirmação. "
        "Nunca prometa precisão, execução ou entrada em tempo real. "
        "Responda em até 180 palavras com: Leitura, Evidências visíveis, "
        "Incertezas e O que confirmar na próxima vela.")
    payload={"model":"gpt-4.1-mini","max_tokens":420,"messages":[{"role":"user","content":[
        {"type":"text","text":instruction},{"type":"image_url","image_url":{"url":data_url,"detail":"high"}}]}]}
    req=Request("https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
    with st.spinner("Analisando a imagem..."):
        try:
            with urlopen(req,timeout=35) as response:
                result=json.load(response)
            answer=result["choices"][0]["message"]["content"]
        except Exception:
            st.error("Não foi possível analisar a imagem. Verifique a chave, os créditos e a conexão.")
            return
    st.subheader("Resultado da análise visual")
    st.write(answer)
    st.caption("Análise pontual de imagem; não é transmissão ao vivo nem sinal garantido. Não executa ordens.")

"""Public, data-free bookmark for the private VERA IA workspace."""
import streamlit as st

HUB = "https://ai-freelancer-pro.effervescentcoach16.chatgpt.site"
st.set_page_config(page_title="VERA IA Freelancer", page_icon="◆", layout="centered", initial_sidebar_state="collapsed")
st.markdown("""
<style>
[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#101412;color:#ffffff}
[data-testid="stHeader"]{background:#101412e8}
.block-container{max-width:640px;padding:4rem 1.2rem 2rem}
.vera-mark{width:55px;height:55px;border-radius:16px;background:linear-gradient(130deg,#087b45,#28b866);display:flex;align-items:center;justify-content:center;color:white;font-size:28px;margin:0 0 22px}
.vera-card{background:linear-gradient(100deg,#101412,#142e1e);border-radius:20px;border:1px solid #428a5c;padding:24px;margin-bottom:20px}
.vera-card h1{color:white;font-size:clamp(1.9rem,6vw,2.7rem);line-height:1.08;margin:0 0 12px}
.vera-card p{color:#e4f4e9;line-height:1.6;margin:0}
[data-testid="stLinkButton"] a{min-height:54px;font-size:1.05rem;font-weight:700;background:linear-gradient(120deg,#087b45,#096c3f);color:#fff;border:1px solid #5adb8a;border-radius:13px}
</style>
<div class="vera-mark" aria-hidden="true">◆</div>
<div class="vera-card"><h1>VERA IA Freelancer</h1><p>Oportunidade escolhida, proposta pronta e serviços em produção — tudo na mesma central.</p></div>
""",unsafe_allow_html=True)
st.link_button("Abrir minha central VERA IA",HUB,type="primary",width="stretch")
st.caption("A central é privada e usa a sua conta do ChatGPT. Este endereço antigo serve somente como atalho; não armazena nem exibe dados dos seus trabalhos.")

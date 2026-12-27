import streamlit as st
import pandas as pd
from pathlib import Path
from urllib.parse import urlparse

st.set_page_config(page_title="Me Nota, Recruta", page_icon="💗", layout="wide")
st.markdown("""<style>
.hero{background:radial-gradient(circle at 100% 100%,#a9c7f4 0 18%,transparent 18.5%),radial-gradient(circle at 0 0,#efb6d0 0 14%,transparent 14.5%),#f7e3ed;border-radius:28px;padding:26px;display:flex;align-items:center;gap:22px;flex-wrap:wrap;color:#292d59}
.hero h1{color:#292d59;font-family:Verdana,sans-serif;font-weight:900;font-size:clamp(26px,5vw,42px);margin:0;padding:0}.hero p{color:#292d59;margin:8px 0}.hero svg{width:115px;flex-shrink:0} [data-testid="stVerticalBlockBorderWrapper"]{border-radius:18px}
</style><div class="hero"><svg viewBox="0 0 120 130" role="img" aria-label="Mascote sorridente"><g transform="rotate(-6 55 65)"><rect x="10" y="15" width="92" height="105" rx="14" fill="#fff" stroke="#d9c8d5" stroke-width="2"/><path d="M24 15H88Q102 15 102 29V40H10V29Q10 15 24 15" fill="#4263ba"/><rect x="42" y="24" width="25" height="6" rx="3" fill="#efb6d0"/><g fill="white" stroke="#292d59" stroke-width="3"><circle cx="35" cy="65" r="14"/><circle cx="77" cy="65" r="14"/></g><g fill="#292d59"><circle cx="40" cy="61" r="8"/><circle cx="82" cy="61" r="8"/></g><g fill="white"><circle cx="43" cy="58" r="3"/><circle cx="85" cy="58" r="3"/></g><g fill="#efb6d0"><ellipse cx="24" cy="86" rx="7" ry="4"/><ellipse cx="88" cy="86" rx="7" ry="4"/></g><path d="M43 85Q56 101 69 85" fill="none" stroke="#292d59" stroke-width="3" stroke-linecap="round"/><path d="M34 108H79" stroke="#c6d9f5" stroke-width="4" stroke-linecap="round"/></g><circle cx="101" cy="20" r="17" fill="#bd2868" stroke="#f7e3ed" stroke-width="3"/><text x="101" y="27" text-anchor="middle" font-size="22" font-weight="bold" fill="white">1</text></svg><div><strong>@menotarecruta</strong><h1>Me Nota, Recruta!</h1><p>Sua próxima oportunidade começa aqui.</p><p>Portal gratuito de vagas • Candidate-se na fonte original.</p></div></div>""", unsafe_allow_html=True)
df = pd.read_csv(Path(__file__).parent / "vagas.csv").fillna("")
demo = st.toggle("Mostrar exemplos fictícios", value=False)
if not demo:
    df = df[df["exemplo"].astype(str).str.lower() != "sim"]
busca = st.text_input("Buscar cargo, empresa ou cidade")
colunas = st.columns(2)
for i, campo in enumerate(["setor", "modalidade", "contrato", "cidade"]):
    with colunas[i % 2]:
        op = st.selectbox(campo.capitalize(), ["Todos"] + sorted(df[campo].unique().tolist()))
        if op != "Todos":
            df = df[df[campo] == op]
if st.checkbox("Somente vagas exclusivas para PCD"):
    df = df[df["pcd"].astype(str).str.lower() == "sim"]
if busca:
    df = df[df[["cargo", "empresa", "cidade"]].apply(lambda r: busca.casefold() in " ".join(r).casefold(), axis=1)]
st.write(f"**{len(df)} oportunidades encontradas**")
if df.empty:
    st.info("Nenhuma vaga disponível com esses filtros. Novas oportunidades serão adicionadas após verificação.")
for _, vaga in df.iterrows():
    with st.container(border=True):
        st.subheader(vaga["cargo"])
        st.write(f'{vaga["empresa"]} · {vaga["cidade"]}')
        st.caption(f'{vaga["setor"]} | {vaga["modalidade"]} | {vaga["contrato"]}')
        if vaga["exemplo"] == "sim":
            st.warning("Exemplo fictício — não aceita candidaturas.")
        elif urlparse(vaga["url"]).scheme == "https" and urlparse(vaga["url"]).netloc:
            st.link_button("Ver vaga na fonte original", vaga["url"])
st.divider()
st.subheader("Mentoria de carreira")
st.write("Prepare-se para sua próxima oportunidade. Mentoria por R$ 45.")
st.caption("Link de inscrição será disponibilizado em breve.")

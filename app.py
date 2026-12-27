import streamlit as st
import pandas as pd
from pathlib import Path
from urllib.parse import urlparse

st.set_page_config(page_title="Me Nota, Recruta", page_icon="💗", layout="wide")
st.title("💗 Me Nota, Recruta")
st.subheader("Sua próxima oportunidade começa aqui.")
st.write("Portal gratuito de vagas. Candidate-se diretamente na fonte original.")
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

import time
import re
import streamlit as st
from hero import render_hero
from resume_models import AREAS, LEVELS, LEVEL_ADVICE, MIME, recommend, for_job, build_docx
from collections import Counter
from public_config import PUBLIC_SUPABASE_URL, PUBLIC_SUPABASE_KEY
from jooble import fetch_catalog
from jobicy import fetch_catalog as fetch_jobicy_catalog
from remotive import fetch_catalog as fetch_remotive_catalog
from himalayas import CatalogLoader, merge_catalog
from portal import (Supabase, ServiceError, public_catalog, filter_jobs, https_url,
                    SETORES, MODALIDADES, CONTRATOS, visible, NIVEIS, FOCO_NIVEIS,
                    row_levels, linkedin_catalog, bank_catalog, is_bank, CATALOG_TARGET, linkedin_search_url)

st.set_page_config(page_title="Me Nota, Recruta!", page_icon="💗", layout="wide")

def setting(key, default=""):
    try:
        return st.secrets.get(key, default)
    except (FileNotFoundError, KeyError, st.errors.StreamlitSecretNotFoundError):
        return default

url = setting("SUPABASE_URL", PUBLIC_SUPABASE_URL) or PUBLIC_SUPABASE_URL
key = setting("SUPABASE_PUBLISHABLE_KEY", PUBLIC_SUPABASE_KEY) or PUBLIC_SUPABASE_KEY
# A chave pública padrão só pertence ao projeto de leitura; nunca use credencial administrativa.
if url.rstrip("/") != PUBLIC_SUPABASE_URL and key == PUBLIC_SUPABASE_KEY:
    key = ""
sb = None
if url and key:
    try:
        sb = Supabase(url, key)
    except ValueError:
        pass
privacy, terms = setting("PRIVACY_URL"), setting("TERMS_URL")
support = setting("SUPPORT_EMAIL")
login_ready = bool(sb and setting("SUPABASE_PUBLISHABLE_KEY") and https_url(privacy) and support)
def save_session(data):
    if not isinstance(data, dict) or not isinstance(data.get("user"), dict) or not data.get("access_token") or not data.get("refresh_token") or not data["user"].get("email"):
        raise ServiceError()
    try:
        expires = time.time() + int(data.get("expires_in", 3600))
    except (ValueError, TypeError, OverflowError):
        raise ServiceError() from None
    st.session_state.auth = {
        "access": data["access_token"], "refresh": data["refresh_token"],
        "email": data["user"]["email"], "expires": expires,
    }
def auth_session():
    session = st.session_state.get("auth")
    if not session or not login_ready:
        return None
    if session["expires"] < time.time() + 60:
        try:
            save_session(sb.refresh(session["refresh"]))
        except ServiceError:
            st.session_state.pop("auth", None)
            return None
    return st.session_state.auth

@st.dialog("Entrar ou criar conta")
def login():
    if not login_ready:
        st.info("Cadastro em preparação. Nenhum dado será solicitado nesta demonstração.")
        st.write("Em breve, você poderá entrar com um código enviado ao seu e-mail.")
        return
    st.write("Use seu e-mail para receber um código de acesso. Não é necessário criar senha.")
    st.markdown(f"Consulte a [Política de privacidade]({privacy}).")
    previous = st.session_state.get("otp_email", "")
    with st.form("email_form", clear_on_submit=False):
        email = st.text_input("E-mail", value=previous, max_chars=254).strip().lower()
        accept = st.checkbox("Li a política de privacidade.")
        send = st.form_submit_button("Enviar código", type="primary", width="stretch")
    if send:
        if not accept or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            st.warning("Informe um e-mail válido e confirme a leitura da política.")
        elif time.time() - st.session_state.get("last_otp", 0) < 60:
            st.warning("Aguarde um minuto antes de solicitar outro código.")
        else:
            st.session_state.last_otp = time.time()
            try:
                sb.send_code(email)
                st.session_state.otp_email = email
                st.success("Se o serviço estiver disponível, o código será enviado ao seu e-mail.")
            except ServiceError:
                st.error("Não foi possível enviar o código. Tente novamente mais tarde.")
    if st.session_state.get("otp_email"):
        with st.form("verify_form", clear_on_submit=True):
            st.caption(f"Código enviado para {st.session_state.otp_email}")
            code = st.text_input("Código de acesso", max_chars=10, type="password")
            verify = st.form_submit_button("Entrar", type="primary", width="stretch")
        if verify:
            try:
                if not code.strip().isdigit():
                    raise ServiceError()
                save_session(sb.verify_code(st.session_state.otp_email, code.strip()))
                st.session_state.pop("otp_email", None)
                st.rerun()
            except ServiceError:
                st.error("Código inválido ou expirado. Solicite um novo código.")

@st.cache_data(ttl=300, show_spinner=False)
def load_db_catalog(endpoint, publishable_key):
    return Supabase(endpoint, publishable_key).catalog()

@st.cache_data(ttl=86400, max_entries=1, show_spinner="Consultando oportunidades no Jooble...")
def load_jooble_catalog(jooble_key, day_catalog):
    return fetch_catalog(jooble_key, target=max(0, CATALOG_TARGET-len(day_catalog)), existing=day_catalog)

@st.cache_resource(max_entries=1)
def get_himalayas_loader(api_key, catalog_version):
    return CatalogLoader(api_key)

@st.cache_resource(max_entries=1)
def get_jobicy_loader(catalog_version):
    return CatalogLoader(fetcher=fetch_jobicy_catalog)

@st.cache_resource(max_entries=1)
def get_remotive_loader(catalog_version):
    return CatalogLoader(fetcher=fetch_remotive_catalog)

@st.cache_data(ttl=300, max_entries=256, show_spinner=False)
def load_db_links(endpoint, publishable_key, ids):
    return Supabase(endpoint, publishable_key).links(ids)

@st.cache_data(max_entries=128, show_spinner=False)
def cached_docx(model):
    return build_docx(model)

render_hero()
session = auth_session()
editorial = linkedin_catalog() + public_catalog() + bank_catalog()
imported = []
jooble_key = setting("JOOBLE_API_KEY")
jooble_status = None
if jooble_key and setting("JOOBLE_ENABLED", False) is True:
    imported, jooble_status = load_jooble_catalog(jooble_key, editorial)
db_rows = []
db_connected = False
if sb:
    try:
        db_rows = [r for r in load_db_catalog(url, key) if visible(r) and not r.get("premium")]
        db_connected = True
    except ServiceError:
        st.warning("Banco de dados indisponível. Mostrando apenas a seleção pública de contingência.")
# Somente vagas autorizadas para acesso público; não exponha registros legados restritos.
base_rows = db_rows if db_connected else editorial
himalayas = get_himalayas_loader(setting("HIMALAYAS_API_KEY"), "catalog-10000-v4") if setting("HIMALAYAS_ENABLED", True) is True else None
jobicy = get_jobicy_loader("catalog-10000-v4") if setting("JOBICY_ENABLED", True) is True else None
remotive = get_remotive_loader("catalog-10000-v5") if setting("REMOTIVE_ENABLED", True) is True else None
sources = [loader for loader in (himalayas, jobicy, remotive) if loader is not None]
initial_updating = any(state == "atualizando" for _, state in [loader.snapshot() for loader in sources])
nav, action = st.columns([2, 1])
with nav:
    st.caption("Todas as vagas gratuitas • Sem login obrigatório")
    if session:
        st.write("💗 Você está conectado.")
with action:
    if session:
        if st.button("Sair", width="stretch"):
            try:
                sb.logout(session["access"])
            except ServiceError:
                pass
            st.session_state.pop("auth", None)
            st.rerun()
    elif st.button("Entrar / Cadastrar", width="stretch"):
        login()
@st.fragment(run_every=5 if initial_updating else None)
def render_catalog():
    snapshots = [loader.snapshot() for loader in (jobicy,himalayas,remotive) if loader is not None]
    incoming = imported + [row for items, _ in snapshots for row in items]
    states = [state for _, state in snapshots]
    updating = "atualizando" in states
    rows = merge_catalog(base_rows, incoming, target=CATALOG_TARGET)
    st.subheader("Encontre sua próxima vaga")
    sector_counts = Counter(r["setor"] for r in rows)
    st.caption(f"{len(rows):,} vagas no catálogo".replace(",", ".") + f" • {len(sector_counts)} setores • Foco em Júnior, Pleno e Sênior")
    st.progress(min(1.0, len(rows)/CATALOG_TARGET), text=f"Meta: {len(rows):,} / {CATALOG_TARGET:,} vagas únicas".replace(",", "."))
    st.caption(f"Banco de dados: conectado • {len(db_rows)} vagas públicas vigentes" if db_connected else "Banco de dados: conexão não confirmada; catálogo de contingência.")
    if updating:
        st.caption(f"Atualizando vagas remotas • {len(rows):,} de {CATALOG_TARGET:,} oportunidades na meta.".replace(",", "."))
    elif "indisponível" in states:
        st.caption("Uma fonte remota está temporariamente indisponível. As demais vagas continuam acessíveis.")
    elif sources and len(rows) < CATALOG_TARGET:
        st.caption("As fontes retornaram menos vagas válidas que a meta neste ciclo. O total exibe apenas anúncios realmente recuperados.")
    if sources:
        st.caption("Vagas remotas para candidatos no Brasil, inclusive internacionais; confirme idioma e requisitos na fonte.")
        links = []
        if himalayas:
            links.append("[Himalayas](https://himalayas.app)")
        if jobicy:
            links.append("[Jobicy](https://jobicy.com)")
        if remotive:
            links.append("[Remotive](https://remotive.com) — anúncios com atraso de 24h")
        st.markdown("Fontes das vagas remotas: " + " • ".join(links) + ".")
    with st.expander("Vagas disponíveis por setor"):
        st.dataframe([{"Setor": area, "Vagas": sector_counts[area]} for area in SETORES if area != "Bancos"],
                     hide_index=True, width="stretch")
        st.caption(f"Bancos: {sum(is_bank(row) for row in rows)} vagas já incluídas nos setores acima.")
    if jooble_status is None:
        st.caption("Fonte Jooble ainda não disponível.")
    elif jooble_status == "parcial":
        st.caption("Jooble retornou parte da meta neste ciclo, sem completar com vagas fictícias.")
    elif jooble_status == "indisponível":
        st.caption("Fonte Jooble temporariamente indisponível. A seleção pública continua acessível.")
    search = st.text_input("Buscar vaga", placeholder="Cargo, empresa, cidade ou setor")
    a, b = st.columns(2)
    with a:
        setor = st.selectbox("Setor", ["Todos"] + SETORES)
        contrato = st.selectbox("Tipo de vaga", ["Todos"] + CONTRATOS)
        nivel = st.selectbox("Nível da vaga", [FOCO_NIVEIS, *NIVEIS, "Todos", "Não informado", "Outros níveis"])
    with b:
        modalidade = st.selectbox("Modalidade", ["Todos"] + MODALIDADES)
        cidade = st.text_input("Cidade / UF", placeholder="Ex.: São Paulo")
    pcd = st.radio("Oportunidades para PcD", ["Todas", "Inclusivas e exclusivas", "Exclusivas"], horizontal=True)
    linkedin_only = st.checkbox("Somente vagas também divulgadas no LinkedIn")
    linkedin_level = nivel if nivel in NIVEIS else ""
    st.link_button("Buscar mais vagas no LinkedIn", linkedin_search_url(linkedin_level, search, setor, cidade), width="stretch")
    if linkedin_only:
        st.caption("Vagas individuais conferidas nas páginas oficiais das empresas. A candidatura é feita na fonte original.")
    if setor == "Bancos":
        st.caption("Vagas em bancos de diferentes áreas. Consulte também as páginas oficiais de carreira.")
        with st.expander("Mais vagas nos sites dos bancos"):
            banks = {
                "Itaú": "https://carreiras.itau.com.br/",
                "Bradesco": "https://banco.bradesco/carreiras/",
                "Santander": "https://www.santander.com.br/institucional/trabalhe-conosco/carreiras/",
                "Nubank": "https://nu.com/pt/careers/location/brazil",
                "C6 Bank": "https://job-boards.greenhouse.io/c6bank",
                "Banco PAN": "https://www.bancopan.com.br/institucional/carreiras/",
                "Banco BV": "https://jobs.lever.co/bv",
            }
            for name, bank_url in banks.items():
                st.link_button(name, bank_url, width="stretch")
    filtered = filter_jobs(rows, search, setor, modalidade, contrato, cidade, pcd, nivel)
    if linkedin_only:
        filtered = [r for r in filtered if r.get("tambem_linkedin") == "sim"]
    filtered.sort(key=lambda r: (r.get("tambem_linkedin") == "sim", any(n in NIVEIS for n in row_levels(r)), r.get("verificada_em") or "", r["cargo"]), reverse=True)
    st.write(f"**{len(filtered)} oportunidades encontradas**")
    # Uma nova busca ou filtro sempre volta à primeira página de resultados.
    filters = (search, setor, contrato, nivel, modalidade, cidade, pcd, linkedin_only)
    if st.session_state.get("last_filters", filters) != filters:
        st.session_state.page = 1
    st.session_state.last_filters = filters
    if not filtered:
        st.info("Não encontramos vagas com esses filtros. Experimente buscar outra área.")
    else:
        per_page = 12
        count = (len(filtered) + per_page - 1) // per_page
        page = st.selectbox("Página", list(range(1, count+1)), key="page") if count > 1 else 1
        subset = filtered[(page - 1)*per_page:page*per_page]
        ids = [r["id"] for r in subset if "url" not in r]
        db_links = {}
        if sb and ids:
            try:
                db_links = load_db_links(url, key, tuple(ids))
            except ServiceError:
                st.warning("Não foi possível consultar os links do banco agora.")
        for index, r in enumerate(subset):
            with st.container(border=True):
                st.caption(f'{r["setor"]} • {"Bancos • " if is_bank(r) else ""}{" / ".join(row_levels(r))} • Acesso livre')
                st.subheader(r["cargo"])
                st.write(f'{r["empresa"]} · {r["cidade"]}')
                st.caption(f'{r["modalidade"]} | {r["contrato"]}')
                if r["pcd"] != "Não informado":
                    st.markdown(f'♿ {r["pcd"]}')
                if r.get("prazo"):
                    st.caption(("Expiração prevista na fonte: " if r.get("fonte") in {"Himalayas","Jobicy"} else "Inscrições até ") + r["prazo"][8:10] + "/" + r["prazo"][5:7] + "/" + r["prazo"][:4])
                if r.get("tambem_linkedin") == "sim":
                    st.caption("Também divulgada no LinkedIn")
                st.caption("Fonte: " + r["fonte"] + " • Consultada em " + r["verificada_em"])
                link = r.get("url") or db_links.get(r["id"])
                if https_url(link):
                    st.link_button({"Jooble":"Ver vaga no Jooble","Himalayas":"Ver vaga no Himalayas","Jobicy":"Ver vaga no Jobicy","Remotive":"Ver vaga no Remotive"}.get(r.get("fonte"),"Ver vaga na fonte original"), link, width="stretch", type="primary")
                else:
                    st.caption("Link temporariamente indisponível.")
                with st.expander("Modelo de currículo para esta vaga"):
                    model = for_job(r)
                    st.write(LEVEL_ADVICE[model["nivel"]])
                    st.caption("Temas sugeridos: " + " · ".join(model["skills"]))
                    st.caption("Sugestão por cargo e setor, não uma análise dos requisitos completos. Mantenha apenas experiências e competências reais.")
                    st.download_button("Baixar currículo editável (.docx)", data=cached_docx(model),
                                       file_name="curriculo_modelo.docx", mime=MIME,
                                       key=f"resume-{page}-{index}-{r['id']}", width="stretch")

    st.caption("As vagas podem encerrar antes do prazo. Confirme os detalhes na página de cada empresa.")
    if initial_updating and not updating:
        st.rerun()

render_catalog()
st.divider()
st.subheader("💗 Modelos de currículo")
st.write("Encontre um modelo profissional gratuito e editável para sua próxima vaga.")
st.caption("Estrutura simples, de uma coluna, pensada para leitura humana e sistemas ATS. Complete os campos com informações verdadeiras e revise a vaga na fonte oficial.")
c1, c2 = st.columns(2)
with c1:
    cv_area = st.selectbox("Área do currículo", list(AREAS), index=list(AREAS).index("Dados e IA"))
with c2:
    cv_level = st.selectbox("Senioridade do currículo", LEVELS)
cv_cargo = st.text_input("Cargo desejado (opcional)", placeholder="Ex.: Analista financeiro")
cv_model = recommend(cv_cargo or cv_area, cv_area, cv_level)
st.write(LEVEL_ADVICE[cv_level])
st.caption("Temas sugeridos: " + " · ".join(cv_model["skills"]))
st.download_button("Baixar modelo em Word (.docx)", data=cached_docx(cv_model),
                   mime=MIME, file_name="curriculo_modelo.docx", key="resume-library", type="primary")
st.caption("Os modelos são sugestões, não garantem aprovação. Não coletamos dados pessoais para gerar os arquivos.")
if support:
    st.caption("Contato: " + support)
if https_url(privacy):
    st.markdown(f"[Privacidade]({privacy})")
if https_url(terms):
    st.markdown(f"[Termos]({terms})")


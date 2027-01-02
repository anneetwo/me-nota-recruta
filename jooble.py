"""Catálogo público opcional da API oficial Jooble, com limite de consultas.

As respostas fornecem links no Jooble, não candidaturas exclusivas. Não se
copiam descrições, não se armazenam credenciais e não se inventam anúncios.
"""
import json
import re
import time
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from portal import today, normalize, https_url

# Termos pesquisados por área; a classificação depende do anúncio, não da busca.
QUERIES = (
    ("Terceiro setor", "ONG, terceiro setor, projetos sociais, captação de recursos"),
    ("Educação", "professor, pedagogo, educador, coordenador pedagógico"),
    ("Saúde", "enfermeiro, técnico enfermagem, médico, farmacêutico, fisioterapeuta"),
    ("Indústria", "operador de produção, indústria, manutenção industrial"),
    ("Turismo e Hotelaria", "hotel, turismo, recepcionista hotel"),
    ("Energia e Sustentabilidade", "energia renovável, sustentabilidade, meio ambiente"),
    ("Pesquisa e Ciência", "pesquisador, cientista, laboratório"),
    ("Imobiliário", "corretor de imóveis, imobiliário"),
    ("Seguros", "seguros, corretor de seguros, sinistros"),
    ("Jurídico e Compliance", "advogado, jurídico, compliance"),
    ("RH", "recursos humanos, recrutamento, departamento pessoal"),
    ("Logística e Operações", "logística, almoxarife, estoque, operações"),
    ("Engenharia", "engenheiro civil, engenheiro mecânico, engenheiro elétrico"),
    ("Design e Criatividade", "designer, design gráfico, UX"),
    ("Comunicação e Conteúdo", "jornalista, redator, comunicação, conteúdo"),
    ("Produto e Projetos", "product manager, analista de projetos, product owner"),
    ("Atendimento ao Cliente", "atendimento ao cliente, suporte ao cliente"),
    ("Varejo e E-commerce", "varejo, e-commerce, operador de loja, caixa"),
    ("Comercial", "vendedor, consultor comercial, executivo de vendas"),
    ("Marketing", "marketing, publicidade, mídia paga"),
    ("Financeiro", "financeiro, contábil, controladoria, tesouraria"),
    ("Bancos", "bancário, gerente de agência, agente bancário"),
    ("Dados e IA", "analista de dados, cientista de dados, engenheiro de dados"),
    ("Tecnologia", "desenvolvedor, engenheiro de software, analista de sistemas"),
    ("Administrativo", "assistente administrativo, auxiliar administrativo, analista administrativo"),
)
PAGE_SIZE = 50
MAX_REQUESTS = 90  # a modalidade gratuita permite 100 consultas por dia
TARGET = PAGE_SIZE * MAX_REQUESTS
CYCLE_SECONDS = 24 * 3600
KEEP_SECONDS = 48 * 3600
NONPROFIT = re.compile(r"\b(ong|terceiro setor|organizacao da sociedade civil|sem fins lucrativos|entidade filantropica)\b")
KNOWN_NONPROFIT = re.compile(r"\b(ciee|aacd|instituto inhotim|instituto promover|iphac|instituto eurofarma)\b")
TITLE_RULES = (
    ("Educação", r"\b(professor[a]?|pedagog\w*|educador[a]?|docente)\b"),
    ("Saúde", r"\b(enfermeir\w*|enfermagem|medic[oa]|farmaceutic\w*|fisioterapeut\w*|dentista|nutricionista)\b"),
    ("Dados e IA", r"\b(dados|data analyst|data scientist|data engineer|machine learning|inteligencia artificial)\b"),
    ("Tecnologia", r"\b(desenvolvedor\w*|developer|software|sistemas|programador\w*|tecnologia)\b"),
    ("Energia e Sustentabilidade", r"\b(energia renovavel|sustentabilidade|meio ambiente|ambiental)\b"),
    ("Pesquisa e Ciência", r"\b(pesquisador\w*|cientista|researcher|laboratorio)\b"),
    ("Jurídico e Compliance", r"\b(advogad\w*|juridic\w*|compliance|paralegal)\b"),
    ("Seguros", r"\b(seguros?|sinistros|atuari\w*)\b"),
    ("Bancos", r"\b(bancari\w*|gerente de agencia|agente bancario)\b"),
    ("RH", r"\b(recursos humanos|recrutamento|recrutador\w*|rh|departamento pessoal)\b"),
    ("Financeiro", r"\b(financeir\w*|contab\w*|controladoria|tesouraria|finance|accountant|fp&a)\b"),
    ("Turismo e Hotelaria", r"\b(hotel\w*|turismo|camareir\w*|guia turistico)\b"),
    ("Imobiliário", r"\b(imobiliari\w*|corretor de imoveis)\b"),
    ("Design e Criatividade", r"\b(designer|design|ux|ui|diretor de arte)\b"),
    ("Comunicação e Conteúdo", r"\b(jornalista|redator\w*|comunicacao|conteudo|copywriter)\b"),
    ("Produto e Projetos", r"\b(product manager|product owner|gerente de produto|projetos|project manager)\b"),
    ("Atendimento ao Cliente", r"\b(atendimento ao cliente|suporte ao cliente|customer success|customer support|telemarketing)\b"),
    ("Varejo e E-commerce", r"\b(varejo|e.commerce|operador de loja|operador de caixa|repositor)\b"),
    ("Marketing", r"\b(marketing|publicidade|midia paga|seo|growth)\b"),
    ("Comercial", r"\b(comercial|vendedor\w*|vendas|sales)\b"),
    ("Logística e Operações", r"\b(logistic\w*|almoxarif\w*|estoque|operacoes|transportes)\b"),
    ("Indústria", r"\b(operador de producao|industria|industrial|soldador|torneiro)\b"),
    ("Engenharia", r"\b(engenheir\w*|engineering)\b"),
    ("Administrativo", r"\b(administrativ\w*|administracao|backoffice|back office)\b"),
)

def category(item):
    company = normalize(item.get("company"))
    title = normalize(item.get("title"))
    snippet = normalize(item.get("snippet"))
    if NONPROFIT.search(title + " " + company) or KNOWN_NONPROFIT.search(company):
        return "Terceiro setor"
    # A descrição é consultada somente para identificar o tipo da instituição.
    if re.search(r"\bsomos (?:uma? |a )?(?:organizacao|entidade|associacao|fundacao|instituicao|ong|instituto)[^.!?]{0,70}sem fins lucrativos\b", snippet):
        return "Terceiro setor"
    for name, rule in TITLE_RULES:
        if re.search(rule, title):
            return name
    return None

def clean(item, consulted):
    if not isinstance(item, dict):
        return None
    ident = str(item.get("id") or "")
    title = str(item.get("title") or "").strip()
    link = item.get("link")
    if not ident.isdigit() or not title or not isinstance(link, str) or not https_url(link):
        return None
    host = urlparse(link).hostname or ""
    if host != "br.jooble.org":
        return None
    setor = category(item)
    if not setor:
        return None
    company = str(item.get("company") or "").strip() or "Não informado"
    city = str(item.get("location") or "").strip() or "Não informado"
    kind = normalize(str(item.get("type") or "") + " " + title)
    contrato = next((v for p, v in [
        (r"\b(estagio|estagiari[oa]|internship|intern)\b", "Estágio"),
        (r"\b(trainee)\b", "Trainee"),
        (r"\b(jovem aprendiz|aprendizagem)\b", "Jovem aprendiz"),
        (r"\bclt\b", "CLT"),
        (r"\b(pessoa juridica|pj)\b", "Pessoa jurídica"),
        (r"\b(full.time|tempo integral)\b", "Tempo integral"),
    ] if re.search(p, kind)), "Não informado")
    modality = next((v for p,v in [
        (r"\b(remoto|remote|home office)\b","Remoto"),
        (r"\b(hibrido|hybrid)\b","Híbrido"),
        (r"\b(presencial|on.site)\b","Presencial"),
    ] if re.search(p, normalize(title+" "+city))), "Não informado")
    return dict(id="jooble-"+ident, cargo=title, empresa=company, cidade=city,
                setor=setor, modalidade=modality, contrato=contrato, pcd="Não informado",
                url=link, verificada_em=consulted.isoformat(), prazo="", fonte="Jooble", premium=False)

def request_page(api_key, keywords, page):
    payload = json.dumps(dict(keywords=keywords, location="Brasil", page=page,
                              ResultOnPage=PAGE_SIZE)).encode()
    req = Request("https://br.jooble.org/api/"+quote(api_key, safe=""),
                  data=payload, headers={"Content-Type":"application/json", "Accept":"application/json"},
                  method="POST")
    with urlopen(req, timeout=5) as response:
        data = json.load(response)
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise ValueError("Resposta inválida")
    return data["jobs"]

def fingerprint(row):
    return tuple(normalize(row.get(field, "")).strip() for field in ("cargo","empresa","cidade"))

def fetch_catalog(api_key, target=TARGET, request_limit=MAX_REQUESTS, fetch=request_page, existing=(),
                  max_seconds=35, pause=None, progress=None):
    """Retorna anúncios distintos e status; sem nova consulta em caso de erro.

    Distribui as chamadas em rodízio e nunca ultrapassa o limite deste ciclo.
    O cache externo é compartilhado pelas sessões, com validade de 24h.
    """
    if not api_key or target <= 0:
        return [], "ok"
    deadline = time.monotonic()+max_seconds
    consulted = today()
    seen_ids = set()
    seen_rows = {fingerprint(r) for r in existing if r.get("empresa") != "Não informado"}
    out = []
    active = list(QUERIES)
    calls, page = 0, 1
    request_limit = min(MAX_REQUESTS, max(0, request_limit))
    target = min(TARGET, target)
    while active and len(out)<target and calls<request_limit:
        next_round = []
        for sector, keywords in active:
            if len(out)>=target or calls>=request_limit or time.monotonic()>=deadline:
                break
            if calls and pause:
                pause(1.1)
            calls += 1
            try:
                batch = fetch(api_key, keywords, page)
            except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
                return out, "indisponível"
            if not isinstance(batch, list):
                return out, "indisponível"
            for item in batch:
                row = clean(item, consulted)
                if not row:
                    continue
                k = fingerprint(row)
                if row["id"] in seen_ids or (row["empresa"] != "Não informado" and k in seen_rows):
                    continue
                seen_ids.add(row["id"])
                if row["empresa"] != "Não informado":
                    seen_rows.add(k)
                out.append(row)
                if len(out)>=target:
                    break
            if progress:
                progress(out)
            if batch:
                next_round.append((sector, keywords))
        if time.monotonic()>=deadline:
            break
        page += 1
        active = next_round
    return out, "ok" if len(out)>=target else "parcial"

def fetch_background(api_key, progress=None, fetch=request_page, pause=time.sleep, now=time.time):
    """Ciclo diário em segundo plano para o CatalogLoader, sem travar a página."""
    timestamp = now()
    def stamp(rows):
        return [dict(r, expira_epoch=timestamp+KEEP_SECONDS, consultada_epoch=timestamp) for r in rows]
    rows, status = fetch_catalog(api_key, fetch=fetch, pause=pause, max_seconds=1800,
                                 progress=(lambda found: progress(stamp(found))) if progress else None)
    return stamp(rows), "pronto" if status == "ok" else status

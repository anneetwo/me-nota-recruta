"""Catálogo remoto autorizado pela API pública do Himalayas.

Dados ficam no processo do portal; nunca em feed para terceiros ou no GitHub.
Termos: https://himalayas.app/terms (API Users, 113).
"""
from datetime import datetime
from hashlib import sha256
from threading import Lock, Thread
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
import json
import re
import time

from portal import normalize, https_url, NIVEIS, job_levels, CATALOG_TARGET

ENDPOINT = "https://himalayas.app/jobs/api/search"
TARGET = CATALOG_TARGET
MAX_PAGES = 360
LEVEL_QUERIES = ("Entry-level", "Mid-level", "Senior")
COMBINED_LEVELS = ",".join(LEVEL_QUERIES)
# Sementes para trazer áreas variadas logo no começo, sem alterar a classificação real.
SECTOR_QUERIES = ("nonprofit", "education", "finance", "healthcare", "legal", "human resources",
                  "customer support", "marketing", "logistics", "product management",
                  "design", "research", "sustainability", "insurance", "travel")
TTL = 12 * 3600
COUNTRY_NAMES = {"brazil", "brasil", "br"}
CONTRACTS = {"full time": "Tempo integral", "part time": "Meio período",
             "contractor": "Contrato", "temporary": "Temporário", "intern": "Estágio"}
RULES = [
    ("Terceiro setor", r"\b(nonprofit|non.profit|not.for.profit|ngo|ong|third sector|terceiro setor|sem fins lucrativos|fundraising|captacao de recursos)\b"),
    ("Jurídico e Compliance", r"\b(legal|lawyer|attorney|counsel|compliance|regulatory affairs|juridic\w*|advogad\w*|paralegal|pld)\b"),
    ("Seguros", r"\b(insurance|underwrit\w*|actuar\w*|seguros?|seguradora\w*|sinistro\w*)\b"),
    ("Educação", r"\b(education|teaching|teacher|tutor|pedagog\w*|docente|professor\w*|educacao|educador\w*|instructional design|learning designer)\b"),
    ("Saúde", r"\b(healthcare|health|nurs\w*|clinical|medical|pharma\w*|enferm\w*|saude|psicolog\w*|psycholog\w*|physician|dental)\b"),
    ("RH", r"\b(human resources|recruit\w*|talent acquisition|people operations|people & culture|hr|rh|recrut\w*|human capital|total rewards)\b"),
    ("Energia e Sustentabilidade", r"\b(renewable energy|solar energy|wind energy|sustainab\w*|energia|environmental|esg|climate)\b"),
    ("Turismo e Hotelaria", r"\b(tourism|travel agent|travel consultant|hospitality|hotel\w*|turismo|hoteleir\w*)\b"),
    ("Imobiliário", r"\b(real estate|property management|imobiliari\w*|corretor de imoveis)\b"),
    ("Indústria", r"\b(manufactur\w*|industrial|production planner|quality control|industria|manufatura)\b"),
    ("Logística e Operações", r"\b(logistics|procurement|supply chain|warehouse|inventory|transportation|operacoes|operations|logistica|compras|suprimentos)\b"),
    ("Dados e IA", r"\b(data scientist|data science|data analyst|data engineer\w*|data analytics|data platform|data governance|analytics engineer|business intelligence|machine learning|artificial intelligence|ai engineer|ml engineer|cientista de dados|analist\w* de dados|engenheir\w* de dados|dados|data|analytics|inteligencia artificial)\b"),
    ("Design e Criatividade", r"\b(designer\w*|design|creative|ux|ui|motion graphics|illustrator|illustration|criativ\w*)\b"),
    ("Produto e Projetos", r"\b(product manager|product management|product owner|product operations|analista de produto\w*|gestao de produto\w*|project manage\w*|program manage\w*|project coordination|gerente de projetos|analista de projetos|scrum master)\b"),
    ("Financeiro", r"\b(finance\w*|financial|accounting|accountant|bookkeep\w*|contab\w*|tesouraria|controladoria|fp&a|audit\w*|payroll|pagamentos|financeir\w*|credit analyst|analista de credito|investments|investment\w*|investimento\w*|pricing|cobranca)\b"),
    ("Atendimento ao Cliente", r"\b(customer success|customer support|customer service|client support|client success|suporte ao cliente|atendimento|contact center|call center|supporting)\b"),
    ("Varejo e E-commerce", r"\b(e.commerce|retail|varejo|merchandis\w*|marketplace|store manager|gerente de loja)\b"),
    ("Comunicação e Conteúdo", r"\b(public relations|content|copywriter|comunicacao|communications|editorial|journalist|jornalista|redator\w*|writer|translator|tradutor\w*)\b"),
    ("Marketing", r"\b(marketing|social media|seo|growth|branding|advertising|publicidade|crm)\b"),
    ("Comercial", r"\b(sales|business development|account manager|vendas|comercial|salesperson|account executive|inside sales)\b"),
    ("Pesquisa e Ciência", r"\b(research scientist|research analyst|scientific|biolog\w*|chemistr\w*|pesquisador\w*|research|laborator\w*)\b"),
    ("Engenharia", r"\b(civil engineer|mechanical engineer|electrical engineer|chemical engineer|structural engineer|engenharia civil|engenharia mecanica|engenharia eletrica|engenharia de producao)\b"),
    ("Tecnologia", r"\b(technology|software|engineer\w*|engineering|developer\w*|programa\w*|cyber\w*|devops|frontend|backend|full.stack|sistemas|tecnologia|cloud|it support|qa|information technology|security engineer)\b"),
    ("Administrativo", r"\b(administrativ\w*|administration|executive assistant|office manager|virtual assistant|office support|back office|backoffice)\b"),
]

def classify(job):
    categories = job.get("categories")
    parents = job.get("parentCategories")
    categories = categories if isinstance(categories, list) else []
    parents = parents if isinstance(parents, list) else []
    # Prefer an explicit job title, then source categories.
    title = normalize(job.get("title"))
    for value in (title, normalize(" ".join(str(x) for x in categories+parents))):
        for name, rule in RULES:
            if re.search(rule, value):
                return name
    return "Outros"

def fingerprint(row):
    return (normalize(row.get("empresa")).strip(), normalize(row.get("cargo")).strip())

def eligible_geo(job):
    locations = job.get("locationRestrictions")
    offsets = job.get("timezoneRestrictions")
    if not isinstance(locations, list) or not isinstance(offsets, list):
        return False
    if locations and not any(normalize(v).strip() in COUNTRY_NAMES for v in locations):
        return False
    if offsets:
        try:
            if not any(float(v) in {-5,-4,-3,-2} for v in offsets):
                return False
        except (TypeError, ValueError):
            return False
    return True

def clean(job, now):
    if not isinstance(job, dict) or not eligible_geo(job):
        return None
    title, company, guid, link = (job.get(k) for k in ("title","companyName","guid","applicationLink"))
    if not all(isinstance(v,str) and v.strip() for v in (title,company,guid,link)):
        return None
    if not https_url(link) or urlparse(link).hostname not in {"himalayas.app", "www.himalayas.app"}:
        return None
    contract = normalize(job.get("employmentType")).replace("-", " ")
    if contract == "volunteer":
        return None
    contract_label = CONTRACTS.get(contract, "Não informado")
    levels = job_levels(title, contract_label, job.get("seniority"))
    if not any(level in NIVEIS for level in levels):
        return None
    try:
        expiry = float(job["expiryDate"])
        if expiry <= now or expiry != expiry:
            return None
        prazo = datetime.fromtimestamp(expiry, ZoneInfo("America/Sao_Paulo")).date().isoformat()
    except (KeyError, ValueError, TypeError, OverflowError, OSError):
        return None
    locations = job["locationRestrictions"]
    city = "Brasil · remoto internacional" if not locations or len(locations)>1 else "Brasil · remoto"
    consulted = datetime.fromtimestamp(now, ZoneInfo("America/Sao_Paulo")).date().isoformat()
    return dict(id="himalayas-"+sha256(guid.encode()).hexdigest()[:24],
                cargo=title.strip(), empresa=company.strip(), cidade=city,
                setor=classify(job), modalidade="Remoto", contrato=contract_label, niveis=levels,
                pcd="Não informado", url=link, verificada_em=consulted,
                prazo=prazo, expira_epoch=expiry, consultada_epoch=now, fonte="Himalayas", premium=False)

def request_page(page, api_key="", seniority=COMBINED_LEVELS, query=""):
    filters = dict(country="BR", sort="recent", page=page, ai_training="hide", seniority=seniority)
    if query:
        filters["q"] = query
    params = urlencode(filters)
    headers = {"Accept":"application/json","User-Agent":"MeNotaRecruta/1.0 (+https://me-nota-recruta.streamlit.app)"}
    if api_key:
        headers["Authorization"] = "Bearer "+api_key
    req = Request(ENDPOINT+"?"+params,headers=headers)
    with urlopen(req,timeout=10) as response:
        data = json.load(response)
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise ValueError("Resposta inválida")
    return data["jobs"]

def fetch_catalog(api_key="", target=TARGET, fetch=request_page, progress=None,
                  pause=time.sleep, now=time.time, max_pages=MAX_PAGES, sector_queries=SECTOR_QUERIES):
    """Busca as três senioridades em conjunto, reduzindo chamadas e duplicatas.
    Uma consulta por segundo; na cota, respeita Retry-After antes de uma nova tentativa.
    """
    result, ids, keys = [], set(), set()
    target = min(TARGET, max(0, target))
    if target == 0:
        return result, "pronto"
    # A busca ampla intercalada com amostras por setor preserva a diversidade e evita
    # ficar restrita aos primeiros anúncios de tecnologia.
    plan = []
    for page, query in enumerate(sector_queries, 1):
        plan.append((page, ""))
        plan.append((1, query))
    plan.extend((page, "") for page in range(len(sector_queries)+1, MAX_PAGES+1))
    broad_exhausted = False
    calls = 0
    for page, query in plan:
        if calls >= min(MAX_PAGES, max_pages):
            break
        if not query and broad_exhausted:
            continue
        if calls:
            pause(1.1)
        calls += 1
        try:
            try:
                batch = fetch(page, api_key, COMBINED_LEVELS, query)
            except HTTPError as exc:
                if exc.code != 429 or calls >= min(MAX_PAGES, max_pages):
                    raise
                try:
                    delay = max(1.1, float(exc.headers.get("Retry-After", "60")))
                except (AttributeError, TypeError, ValueError):
                    delay = 60
                # Longa espera ou cota diária: encerre o ciclo em vez de sobrecarregar.
                if delay > 120:
                    raise
                pause(delay)
                calls += 1
                batch = fetch(page, api_key, COMBINED_LEVELS, query)
            if not isinstance(batch, list):
                raise ValueError("Resposta inválida")
        except (HTTPError, URLError, OSError, TimeoutError, ValueError, TypeError):
            return result, "parcial" if result else "indisponível"
        if not batch:
            if not query:
                broad_exhausted = True
            continue
        timestamp = now()
        for job in batch:
            row = clean(job,timestamp)
            if not row:
                continue
            k = fingerprint(row)
            if row["id"] in ids or k in keys:
                continue
            ids.add(row["id"]); keys.add(k); result.append(row)
            if len(result)>=target:
                break
        if progress:
            progress(result)
        if len(result)>=target:
            return result, "pronto"
    return result, "parcial"

class CatalogLoader:
    """Uma atualização compartilhada por processo; publicação incremental e cache."""
    def __init__(self, api_key="", fetcher=fetch_catalog, clock=time.time, ttl=TTL, max_age=24*3600):
        self.ttl, self.max_age = ttl, max_age
        self.api_key, self.fetcher, self.clock = api_key, fetcher, clock
        self.lock = Lock()
        self.rows, self.state, self.started = [], "inicial", None
        self.previous = []

    def _publish(self, rows):
        with self.lock:
            self.rows = rows.copy()

    def _refresh(self):
        try:
            rows, state = self.fetcher(self.api_key, progress=self._publish)
        except Exception:
            # Falhas externas não interrompem o app nem revelam a chave.
            rows, state = self.rows.copy(), "indisponível"
        with self.lock:
            # Falhas parciais não apagam o último catálogo válido. A validade
            # de cada anúncio continua sendo aplicada em snapshot().
            self.rows = (rows.copy() if state == "pronto" else
                         merge_catalog(rows, self.previous))
            self.state = state
            self.previous = []

    def snapshot(self):
        with self.lock:
            timestamp = self.clock()
            if self.state != "atualizando" and (self.started is None or timestamp-self.started>=self.ttl):
                self.started = timestamp
                # Preserve os anúncios do último ciclo durante a atualização, até max_age.
                self.previous = self.rows.copy() if self.started is not None else []
                self.rows, self.state = [], "atualizando"
                Thread(target=self._refresh,daemon=True).start()
            current = merge_catalog(self.rows, self.previous)
            return [r for r in current if r["expira_epoch"] > timestamp and
                    r.get("consultada_epoch", 0) >= timestamp-self.max_age], self.state

def merge_catalog(base, imported, target=TARGET):
    """Preserva os anúncios editoriais; deduplica as importações e limita a meta."""
    out, ids, urls, keys = [], set(), set(), set()
    for row in base:
        if len(out) >= target:
            break
        ident, link = row["id"], row.get("url")
        if ident in ids or (link and link in urls):
            continue
        out.append(row)
        ids.add(ident)
        if link:
            urls.add(link)
        keys.add(fingerprint(row))
    for row in imported:
        if len(out) >= target:
            break
        k = fingerprint(row)
        link = row.get("url")
        if row["id"] in ids or k in keys or (link and link in urls):
            continue
        if row.get("fonte") == "Jooble":
            # Mesmo cargo e empresa em outra cidade é outra vaga; sem empresa, só ID e link identificam.
            k = ("jooble", row["id"]) if row["empresa"] == "Não informado" else k + (normalize(row["cidade"]).strip(),)
            if k in keys:
                continue
        out.append(row)
        ids.add(row["id"])
        if link:
            urls.add(link)
        keys.add(k)
    return out


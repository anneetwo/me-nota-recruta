"""Catálogo remoto autorizado pela API pública do Himalayas.

Dados ficam no processo do portal; nunca em feed para terceiros ou no GitHub.
Termos: https://himalayas.app/terms (API Users, 113).
"""
from collections import deque
from datetime import datetime, timezone
from hashlib import sha256
from threading import Lock, Thread
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
import json
import re
import time

from portal import normalize, https_url, today, NIVEIS, job_levels

ENDPOINT = "https://himalayas.app/jobs/api/search"
TARGET = 1000
MAX_PAGES = 90
LEVEL_QUERIES = ("Entry-level", "Mid-level", "Senior")
TTL = 12 * 3600
COUNTRY_NAMES = {"brazil", "brasil", "br"}
CONTRACTS = {"full time": "Tempo integral", "part time": "Meio período",
             "contractor": "Contrato", "temporary": "Temporário", "intern": "Estágio"}
RULES = [
    ("Terceiro setor", r"\b(nonprofit|non.profit|not.for.profit|ngo|ong|third sector|terceiro setor|sem fins lucrativos)\b"),
    ("Educação", r"\b(education|teaching|teacher|tutor|pedagog\w*|docente|professor\w*|educa[cç][aã]o|educador\w*|instructional design)\b"),
    ("Financeiro", r"\b(finance\w*|financial|accounting|accountant|bookkeep\w*|contab\w*|tesouraria|controladoria|fp&a|audit\w*|payroll|pagamentos|financeir\w*)\b"),
    ("RH", r"\b(human resources|recruit\w*|talent acquisition|people operations|hr|rh|recrut\w*)\b"),
    ("Saúde", r"\b(healthcare|health|nurs\w*|clinical|medical|pharma\w*|enferm\w*|saude|psicolog\w*|psycholog\w*)\b"),
    ("Marketing", r"\b(marketing|public relations|social media|content|copywriter|seo|growth|comunicacao|communications|branding|advertising|publicidade)\b"),
    ("Tecnologia", r"\b(technology|software|engineer\w*|engineering|developer\w*|programa\w*|data|dados|analytics|cyber\w*|devops|frontend|backend|full.stack|sistemas|tecnologia|machine learning|ai|cloud|it support|product design|designer|design|qa)\b"),
    ("Comercial", r"\b(sales|business development|account manager|customer success|customer support|customer service|vendas|comercial|suporte ao cliente|atendimento|e.commerce|retail)\b"),
    ("Administrativo", r"\b(administrativ\w*|administration|operations|operacoes|executive assistant|office manager|project manage\w*|program manage\w*|project coordination|logistics|procurement|supply chain|virtual assistant)\b"),
]

def classify(job):
    categories = job.get("categories") or []
    parents = job.get("parentCategories") or []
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
                prazo=prazo, expira_epoch=expiry, fonte="Himalayas", premium=False)

def request_page(page, api_key="", seniority="Entry-level"):
    params = urlencode(dict(country="BR", sort="recent", page=page, ai_training="hide", seniority=seniority))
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
                  pause=time.sleep, now=time.time, max_pages=MAX_PAGES):
    """Busca paginada, no máximo uma consulta iniciada por segundo. Sem repetição em erros."""
    result, ids, keys = [], set(), set()
    target = min(TARGET, max(0,target))
    if target == 0:
        return result, "pronto"
    # Alterna as três senioridades para não concentrar o catálogo em um único nível.
    active = deque((level, 1) for level in LEVEL_QUERIES)
    for attempt in range(min(MAX_PAGES, max_pages)):
        if not active:
            break
        level, page = active.popleft()
        if attempt:
            pause(1.1)
        try:
            batch = fetch(page, api_key, level)
            if not isinstance(batch,list):
                raise ValueError("Resposta inválida")
        except (HTTPError, URLError, OSError, TimeoutError, ValueError, TypeError):
            return result, "parcial" if result else "indisponível"
        if not batch:
            continue
        active.append((level, page + 1))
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
    def __init__(self, api_key="", fetcher=fetch_catalog, clock=time.time):
        self.api_key, self.fetcher, self.clock = api_key, fetcher, clock
        self.lock = Lock()
        self.rows, self.state, self.started = [], "inicial", None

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
            self.rows, self.state = rows.copy(), state

    def snapshot(self):
        with self.lock:
            timestamp = self.clock()
            if self.state != "atualizando" and (self.started is None or timestamp-self.started>=TTL):
                self.started = timestamp
                # Snapshot novo, sem manter vagas de ciclos anteriores que possam ter encerrado.
                self.rows, self.state = [], "atualizando"
                Thread(target=self._refresh,daemon=True).start()
            return [r for r in self.rows if r["expira_epoch"]>timestamp], self.state

def merge_catalog(base, imported, target=TARGET):
    """Preserva as vagas nacionais existentes; completa com vagas remotas até a meta."""
    out = list(base)
    ids = {r["id"] for r in out}
    keys = {fingerprint(r) for r in out}
    for row in imported:
        if len(out)>=target:
            break
        k = fingerprint(row)
        if row["id"] in ids or k in keys:
            continue
        out.append(row); ids.add(row["id"]); keys.add(k)
    return out

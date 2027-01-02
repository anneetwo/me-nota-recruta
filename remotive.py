"""Public listings, with attribution and original links per Remotive API terms.
No descriptions, persistence, resale, third-party syndication or required signups.
https://remotive.com/remote-jobs/api
"""
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
from himalayas import classify, fingerprint
from portal import CATALOG_TARGET, https_url, normalize, job_levels

ENDPOINT = "https://remotive.com/api/remote-jobs"
VALID_GEO = {"brazil", "brasil", "latam", "latin america", "south america",
             "america latina", "america do sul", "worldwide", "anywhere"}
CONTRACTS = {"full_time": "Tempo integral", "part_time": "Meio período",
             "contract": "Contrato", "freelance": "Contrato", "internship": "Estágio"}
CATEGORY = {"ai / ml": "Dados e IA", "data analysis": "Dados e IA",
            "project management": "Produto e Projetos", "product": "Produto e Projetos",
            "medical": "Saúde", "writing": "Comunicação e Conteúdo",
            "sales / business": "Comercial", "customer service": "Atendimento ao Cliente"}

def clean(job, timestamp):
    if not isinstance(job, dict):
        return None
    ident = str(job.get("id") or "")
    title, company, link = (job.get(k) for k in ("title", "company_name", "url"))
    if not ident.isdigit() or not all(isinstance(v, str) and v.strip() for v in (title, company, link)):
        return None
    if not https_url(link) or urlparse(link).hostname not in {"remotive.com", "www.remotive.com"}:
        return None
    geo = normalize(job.get("candidate_required_location"))
    # Do not interpret ambiguous geography or exceptions as Brazil eligibility.
    if re.search(r"\b(except|excluding|exclude|not|only)\b", geo):
        return None
    if not any(token.strip() in VALID_GEO for token in re.split(r"[,;/|]", geo)):
        return None
    try:
        published = datetime.fromisoformat(job["publication_date"].replace("Z", "+00:00"))
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published.timestamp() > timestamp + 3600:
            return None
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError, OSError):
        return None
    contract = CONTRACTS.get(normalize(job.get("job_type")), "Não informado")
    category = classify({"title": title, "categories": [job.get("category", "")]})
    if category == "Outros":
        category = CATEGORY.get(normalize(job.get("category")), category)
    return dict(id="remotive-"+ident, cargo=title.strip(), empresa=company.strip(),
                cidade="Brasil · remoto internacional", setor=category, modalidade="Remoto",
                contrato=contract, niveis=job_levels(title, contract), pcd="Não informado",
                url=link, verificada_em=datetime.fromtimestamp(timestamp, ZoneInfo("America/Sao_Paulo")).date().isoformat(),
                prazo="", expira_epoch=timestamp+86400, consultada_epoch=timestamp,
                fonte="Remotive", premium=False)

def request_snapshot():
    req = Request(ENDPOINT, headers={"Accept": "application/json",
        "User-Agent": "MeNotaRecruta/1.0 (+https://me-nota-recruta.streamlit.app)"})
    with urlopen(req, timeout=20) as res:
        return json.load(res)

def fetch_catalog(_api_key="", target=CATALOG_TARGET, fetch=request_snapshot, progress=None, now=time.time):
    """Single complete snapshot, cached by CatalogLoader for 12 hours."""
    try:
        data = fetch()
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise ValueError("Resposta inválida")
        if data.get("job-count") != len(data["jobs"]):
            raise ValueError("Snapshot incompleto")
    except (HTTPError, URLError, OSError, TimeoutError, ValueError, TypeError):
        return [], "indisponível"
    rows, ids, keys = [], set(), set()
    timestamp = now()
    for item in data["jobs"]:
        if len(rows) >= min(CATALOG_TARGET, max(0, target)):
            break
        row = clean(item, timestamp)
        if not row or row["id"] in ids or fingerprint(row) in keys:
            continue
        ids.add(row["id"]); keys.add(fingerprint(row)); rows.append(row)
    if progress:
        progress(rows)
    return rows, "pronto"

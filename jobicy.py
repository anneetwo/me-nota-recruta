"""Fonte de vagas remotas autorizada a ser exibida em sites próprios.

Documentação e termos: https://jobicy.com/jobs-rss-feed
API pública gratuita: preservar exatamente a URL devolvida e atribuir a fonte.
Não usa a API comercial, não solicita candidaturas nem expõe descrições.
"""
from datetime import datetime, timezone
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
import json
import re
import time

from himalayas import classify, fingerprint
from portal import CATALOG_TARGET, NIVEIS, https_url, normalize, job_levels

ENDPOINT = "https://jobicy.com/api/jobs"
GEO = "brazil,latam,anywhere"
LEVELS = "entry-level,junior,midweight,senior"
TYPES = "contract,full-time,part-time"
MAX_PAGES = 60
CONTRACTS = {"full-time": "Tempo integral", "part-time": "Meio período", "contract": "Contrato"}
VALID_GEO = {"brazil", "brasil", "latam", "latin america", "america latina", "anywhere", "worldwide"}

def clean(job, now):
    if not isinstance(job, dict):
        return None
    ident = str(job.get("id") or "")
    title, company, link = (job.get(k) for k in ("jobTitle", "companyName", "url"))
    if not ident.isdigit() or not all(isinstance(v, str) and v.strip() for v in (title, company, link)):
        return None
    if not https_url(link) or urlparse(link).hostname not in {"jobicy.com", "www.jobicy.com"}:
        return None
    geo = normalize(job.get("jobGeo"))
    if not any(token.strip() in VALID_GEO for token in re.split(r"[,;/|]", geo)):
        return None
    types = job.get("jobTypeSlugs")
    if not isinstance(types, list):
        types = [normalize(t).replace(" ", "-") for t in (job.get("jobType") or [])] if isinstance(job.get("jobType"), list) else []
    if any(normalize(t) in {"internship", "volunteer", "intern"} for t in types):
        return None
    contract = next((CONTRACTS.get(normalize(t)) for t in types if normalize(t) in CONTRACTS), "Não informado")
    raw_levels = job.get("jobLevelSlugs")
    if not isinstance(raw_levels, list):
        raw_levels = [normalize(job.get("jobLevel")).replace(" ", "-")]
    levels = job_levels(title, contract, raw_levels)
    if not any(level in NIVEIS for level in levels):
        return None
    try:
        def parse_iso(value):
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()
        published = parse_iso(job["pubDate"])
        # Não utilizar a data da janela de sete dias como prazo de candidatura.
        expiry = parse_iso(job["expiryDate"]) if job.get("expiryDate") else None
        if published > now + 3600 or now - published > 7*86400 or (expiry is not None and expiry <= now):
            return None
    except (ValueError, KeyError, AttributeError, TypeError, OverflowError, OSError):
        return None
    categories = job.get("jobIndustry")
    if not isinstance(categories, list):
        categories = []
    tz = ZoneInfo("America/Sao_Paulo")
    return dict(id="jobicy-"+ident, cargo=title.strip(), empresa=company.strip(),
                cidade="Brasil · remoto internacional", setor=classify({"title":title,"categories":categories}),
                modalidade="Remoto", contrato=contract, niveis=levels, pcd="Não informado",
                url=link, verificada_em=datetime.fromtimestamp(now,tz).date().isoformat(),
                prazo=datetime.fromtimestamp(expiry,tz).date().isoformat() if expiry else "",
                expira_epoch=min(expiry or float("inf"), published+7*86400, now+24*3600),
                consultada_epoch=now, fonte="Jobicy", premium=False)

def request_page(cursor=None):
    params = dict(count=100, geo=GEO, level=LEVELS, type=TYPES)
    if cursor:
        params["cursor"] = cursor
    req = Request(ENDPOINT+"?"+urlencode(params), headers={
        "Accept": "application/json",
        "User-Agent": "MeNotaRecruta/1.0 (+https://me-nota-recruta.streamlit.app)",
    })
    with urlopen(req, timeout=12) as res:
        data = json.load(res)
    if not isinstance(data, dict) or data.get("success") is False or not isinstance(data.get("jobs"), list):
        raise ValueError("Resposta inválida")
    return data

def fetch_catalog(_api_key="", target=CATALOG_TARGET, fetch=request_page, progress=None,
                  pause=time.sleep, now=time.time, max_pages=MAX_PAGES):
    """Consulta paginada com cursores opacos; no máximo uma chamada por segundo."""
    result, ids, keys, visited = [], set(), set(), set()
    target = max(0, min(target, CATALOG_TARGET))
    if target == 0:
        return [], "pronto"
    cursor = None
    for page in range(min(MAX_PAGES, max_pages)):
        if page:
            pause(1.1)
        try:
            try:
                data = fetch(cursor)
            except HTTPError as exc:
                if exc.code != 429:
                    raise
                try:
                    delay = max(1.1, float(exc.headers.get("Retry-After", "60")))
                except (TypeError, ValueError, AttributeError):
                    delay = 60
                if delay > 120:
                    raise
                pause(delay)
                data = fetch(cursor)
            if not isinstance(data, dict) or not isinstance(data.get("jobs"), list) or data.get("success") is False:
                raise ValueError("Resposta inválida")
        except (HTTPError, URLError, OSError, TimeoutError, ValueError, TypeError):
            return result, "parcial" if result else "indisponível"
        timestamp = now()
        for job in data["jobs"]:
            row = clean(job, timestamp)
            if not row:
                continue
            key = fingerprint(row)
            if row["id"] in ids or key in keys:
                continue
            ids.add(row["id"]); keys.add(key); result.append(row)
            if len(result) >= target:
                break
        if progress:
            progress(result)
        if len(result) >= target:
            return result, "pronto"
        cursor = data.get("nextCursor")
        if cursor is None:
            return result, "pronto"
        if not isinstance(cursor, str) or not cursor or cursor in visited:
            return result, "parcial"
        visited.add(cursor)
    return result, "parcial"

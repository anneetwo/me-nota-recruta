"""Regras de catálogo e cliente Supabase sem persistir credenciais no disco."""
import csv
import logging
import json
import re
import unicodedata
from datetime import date, timedelta, datetime
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent
CATALOG_TARGET = 10000
SETORES = ["Educação", "Financeiro", "Tecnologia", "Administrativo", "Comercial", "Saúde",
           "Marketing", "RH", "Terceiro setor", "Bancos", "Dados e IA", "Design e Criatividade",
           "Jurídico e Compliance", "Logística e Operações", "Engenharia", "Produto e Projetos",
           "Atendimento ao Cliente", "Varejo e E-commerce", "Seguros", "Comunicação e Conteúdo",
           "Turismo e Hotelaria", "Energia e Sustentabilidade", "Pesquisa e Ciência",
           "Imobiliário", "Indústria", "Outros"]
MODALIDADES = ["Remoto", "Híbrido", "Presencial", "Não informado"]
CONTRATOS = ["Estágio", "Trainee", "Jovem aprendiz", "CLT", "Efetivo", "Docente", "Pessoa jurídica", "Tempo integral", "Meio período", "Contrato", "Temporário", "Não informado"]
PCD = ["Também para PcD", "Exclusiva para PcD", "Não informado"]
NIVEIS = ["Júnior", "Pleno", "Sênior"]
FOCO_NIVEIS = "Júnior, Pleno e Sênior"
SOURCE_LEVELS = {"entry-level": "Júnior", "junior": "Júnior", "mid-level": "Pleno",
                 "midweight": "Pleno", "senior": "Sênior"}

class ServiceError(Exception):
    def __init__(self, status=0):
        self.status = status
        super().__init__("Serviço indisponível ou solicitação recusada.")

def today():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()

def https_url(value):
    if not isinstance(value, str):
        return False
    try:
        p = urlparse(value or "")
        return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password
    except ValueError:
        return False

def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKD", str(text or "")) if not unicodedata.combining(c)).casefold()

def job_levels(cargo, contrato="", source_levels=None):
    """Use senioridade estruturada ou explicitamente indicada; não invente níveis."""
    title, contract = normalize(cargo), normalize(contrato)
    if re.search(r"\b(estagio|estagiari[oa]s?|intern|internship|trainee|aprendiz|voluntari[oa]s?|volunteer)\b", title + " " + contract):
        return ["Outros níveis"]
    if isinstance(source_levels, (list, tuple)) and source_levels:
        found = {SOURCE_LEVELS.get(normalize(v).strip()) for v in source_levels}
        levels = [level for level in NIVEIS if level in found]
        if levels:
            return levels
        if any(normalize(v).strip() in {"manager", "director", "executive"} for v in source_levels):
            return ["Outros níveis"]
    rules = [r"\b(junior|jr)\b", r"\b(pleno|pl|mid[- ]level|intermediate)\b",
             r"\b(senior|sr|snr)\b"]
    levels = [level for level, rule in zip(NIVEIS, rules) if re.search(rule, title)]
    return levels or ["Não informado"]

# Segmento independente da função: a vaga também continua no setor profissional.
BANK_EMPLOYERS = {
    "itau", "itau unibanco", "itau bba", "banco itau", "bradesco", "banco bradesco",
    "santander", "santander brasil", "banco santander", "nubank", "nu bank", "c6 bank",
    "banco c6", "banco pan", "banco bv", "bv", "banco safra", "safra", "btg pactual",
    "banco btg pactual", "banco inter", "banco do brasil", "banco bmg", "banco daycoval",
    "banco abc brasil", "caixa economica federal", "banrisul", "banco original",
    "jpmorgan chase", "jpmorgan", "citibank", "hsbc", "deutsche bank"
}

def is_bank(row):
    name = normalize(row.get("empresa")).strip()
    name = re.sub(r"\s+(s\.?a\.?|ltda\.?|inc\.?|plc)$", "", name).strip()
    return name in BANK_EMPLOYERS or row.get("setor") == "Bancos"

def row_levels(row):
    return row.get("niveis") or job_levels(row.get("cargo"), row.get("contrato"))

def linkedin_search_url(nivel, search="", setor="Todos", cidade=""):
    """Abre uma pesquisa no LinkedIn; não consulta nem reproduz seus anúncios."""
    words = [search.strip(), setor if setor != "Todos" else "", nivel]
    return "https://www.linkedin.com/jobs/search/?" + urlencode({
        "keywords": " ".join(word for word in words if word),
        "location": cidade.strip() or "Brasil",
    })

def visible(row, now=None):
    now = now or today()
    try:
        return date.fromisoformat(row["verificada_em"]) >= now - timedelta(days=7) and (
            not row.get("prazo") or date.fromisoformat(row["prazo"]) >= now
        )
    except (KeyError, ValueError, TypeError):
        return False

def _read_catalog(filename, now=None):
    try:
        with (ROOT / "data" / filename).open(encoding="utf-8", newline="") as f:
            return [dict(r, premium=False) for r in csv.DictReader(f) if visible(r, now) and https_url(r.get("url"))]
    except (OSError, UnicodeError, csv.Error):
        logging.getLogger(__name__).warning("Catálogo editorial indisponível: %s", filename)
        return []

def public_catalog(now=None):
    return _read_catalog("vagas_publicas.csv", now)

def bank_catalog(now=None):
    return _read_catalog("vagas_bancos.csv", now)

def linkedin_catalog(now=None):
    """Vagas de páginas oficiais com divulgação correspondente no LinkedIn, verificadas individualmente."""
    return _read_catalog("vagas_linkedin.csv", now)

def combine_editorial_and_db(public, db_rows):
    """Evita duplicar o mesmo anúncio editorial no CSV e no banco."""
    local = {row["id"]: row for row in public}
    selected = []
    for row in db_rows:
        external = row.get("external_id")
        if row.get("source_id") == "editorial" and external in local:
            # Metadados do banco são autoritativos; mantenha o link no banco.
            del local[external]
        selected.append(row)
    return list(local.values()) + selected


def filter_jobs(rows, search="", setor="Todos", modalidade="Todos", contrato="Todos", cidade="", pcd="Todas", nivel="Todos"):
    words = normalize(search).split()
    aliases = {"dados": "data", "data": "dados", "analista": "analyst", "analyst": "analista",
               "estagio": "intern", "intern": "estagio", "financeiro": "finance", "finance": "financeiro"}
    def matches(row):
        haystack = normalize(" ".join([row["cargo"], row["empresa"], row["cidade"], row["setor"], row["contrato"], row["modalidade"], " ".join(row_levels(row)), "bancos" if is_bank(row) else ""]))
        return all(w in haystack or (aliases.get(w) and aliases[w] in haystack) for w in words)
    return [r for r in rows if
            (nivel == "Todos" or (nivel == FOCO_NIVEIS and any(n in NIVEIS for n in row_levels(r))) or nivel in row_levels(r)) and
            (setor == "Todos" or (setor == "Bancos" and is_bank(r)) or
             (setor == "Tecnologia" and r["setor"] == "Dados e IA") or r["setor"] == setor) and
            (modalidade == "Todos" or r["modalidade"] == modalidade) and
            (contrato == "Todos" or r["contrato"] == contrato) and
            normalize(cidade) in normalize(r["cidade"]) and
            (pcd == "Todas" or (pcd == "Inclusivas e exclusivas" and r["pcd"] in PCD[:2]) or
             (pcd == "Exclusivas" and r["pcd"] == PCD[1])) and
            matches(r)]

class Supabase:
    def __init__(self, url, key):
        if not https_url(url) or not key:
            raise ValueError("Configuração inválida")
        self.url, self.key = url.rstrip("/"), key

    def call(self, path, method="GET", body=None, token=None, params=None, extra_headers=None):
        if params:
            path += "?" + urlencode(params, doseq=True)
        headers = {"apikey": self.key, "Content-Type": "application/json", "Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        elif self.key.startswith("eyJ"):
            headers["Authorization"] = "Bearer " + self.key
        headers.update(extra_headers or {})
        req = Request(self.url + path, method=method, headers=headers,
                      data=json.dumps(body).encode() if body is not None else None)
        try:
            with urlopen(req, timeout=15) as res:
                raw = res.read()
                return json.loads(raw) if raw else None
        except HTTPError as exc:
            raise ServiceError(exc.code) from None
        except (URLError, TimeoutError, ValueError):
            raise ServiceError() from None

    def send_code(self, email):
        return self.call("/auth/v1/otp", "POST", {"email": email, "create_user": True})

    def verify_code(self, email, code):
        return self.call("/auth/v1/verify", "POST", {"email": email, "token": code, "type": "email"})

    def refresh(self, refresh_token):
        return self.call("/auth/v1/token", "POST", {"refresh_token": refresh_token}, params={"grant_type": "refresh_token"})

    def logout(self, token):
        return self.call("/auth/v1/logout", "POST", token=token)

    def catalog(self):
        # Paginação explícita segundo o limite padrão do PostgREST. URLs ficam em outra tabela.
        out = []
        for offset in range(0, 50000, 500):
            page = self.call("/rest/v1/jobs", params={
                "select": "id,source_id,external_id,cargo,empresa,cidade,setor,modalidade,contrato,pcd,premium,verificada_em,prazo,fonte,tambem_linkedin",
                "order": "id.asc", "limit": 500, "offset": offset,
            }) or []
            if not isinstance(page, list) or any(not isinstance(row, dict) for row in page):
                raise ServiceError()
            out.extend(page)
            if len(page) < 500:
                break
        return out

    def has_access(self, token):
        return self.call("/rest/v1/rpc/has_premium_access", "POST", {}, token=token) is True

    def links(self, ids, token=None):
        if not ids:
            return {}
        # IDs gerados como UUID no banco e validados antes de compor filtro.
        from uuid import UUID
        keys = [str(UUID(str(i))) for i in ids]
        rows = self.call("/rest/v1/job_links", token=token, params={
            "select": "job_id,url", "job_id": "in.(" + ",".join(keys) + ")"
        }) or []
        return {r["job_id"]: r["url"] for r in rows if https_url(r["url"])}


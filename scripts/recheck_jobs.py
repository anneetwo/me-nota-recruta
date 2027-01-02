"""Confere diariamente se as vagas editoriais seguem abertas nas páginas das empresas.

Aberta: renova a data de verificação. Encerrada com confirmação da fonte: desativa.
Sem resposta conclusiva: não altera nada, e a vaga expira sozinha em sete dias.
Com DRY_RUN=true, apenas mostra o que faria.
"""
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from portal import ServiceError, Supabase, today
from scripts.sync_jobs import key_problem

OPEN, CLOSED, UNKNOWN = "aberta", "encerrada", "sem confirmação"
# Muitos encerramentos de uma vez indicam mudança nos sites, não vagas fechadas.
MAX_CLOSED_SHARE = 0.4
AGENT = "MeNotaRecruta/1.0 (+https://me-nota-recruta.streamlit.app)"

def get(url):
    """Devolve (status HTTP, texto); 404 e 410 são respostas, não falhas."""
    try:
        with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except HTTPError as exc:
        if exc.code in (404, 410):
            return exc.code, ""
        raise

class NextData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside, self.text = False, ""
    def handle_starttag(self, tag, attrs):
        self.inside = tag == "script" and dict(attrs).get("id") == "__NEXT_DATA__"
    def handle_endtag(self, tag):
        self.inside = False
    def handle_data(self, data):
        if self.inside:
            self.text += data

def check_gupy(external_id, url, fetch, day):
    status, body = fetch(url)
    parser = NextData()
    parser.feed(body)
    if status != 200 or not parser.text:
        return UNKNOWN, None
    job = json.loads(parser.text)["props"]["pageProps"]["job"]
    if str(job.get("id")) != external_id.rsplit("-", 1)[-1]:
        return UNKNOWN, None
    if job.get("status") == "closed":
        return CLOSED, None
    if job.get("status") != "published" or not job.get("registerEndDate"):
        return UNKNOWN, None
    deadline = date.fromisoformat(job["registerEndDate"][:10])
    return (CLOSED, None) if deadline < day else (OPEN, deadline.isoformat())

def check_by_id(api_url, job_id, fetch):
    status, body = fetch(api_url)
    if status in (404, 410):
        return CLOSED, None
    return (OPEN, None) if str(json.loads(body).get("id")) == job_id else (UNKNOWN, None)

def check(external_id, url, fetch=get, day=None):
    parsed = urlparse(url)
    host, parts = parsed.hostname or "", [p for p in parsed.path.split("/") if p]
    try:
        if host.endswith(".gupy.io"):
            return check_gupy(external_id, url, fetch, day or today())
        if host == "job-boards.greenhouse.io" and len(parts) == 3 and parts[1] == "jobs":
            return check_by_id(f"https://boards-api.greenhouse.io/v1/boards/{parts[0]}/jobs/{parts[2]}", parts[2], fetch)
        if host == "jobs.lever.co" and len(parts) == 2:
            # A API do Lever omite vagas que a página pública mantém abertas; vale a página.
            status, body = fetch(f"https://jobs.lever.co/{parts[0]}/{parts[1]}")
            if status in (404, 410):
                return CLOSED, None
            return (OPEN if f"{parts[1]}/apply" in body else UNKNOWN), None
        if host == "jobs.ashbyhq.com" and len(parts) == 2:
            _, body = fetch(f"https://api.ashbyhq.com/posting-api/job-board/{parts[0]}")
            ids = {job["id"] for job in json.loads(body)["jobs"]}
            return (UNKNOWN if not ids else OPEN if parts[1] in ids else CLOSED), None
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"Falha ao ler {host} ({type(exc).__name__}, HTTP {getattr(exc, 'code', 0)}).")
    return UNKNOWN, None

def main(fetch=get, pause=time.sleep):
    dry = os.getenv("DRY_RUN", "").lower() == "true"
    url = (os.getenv("SUPABASE_URL") or "").strip()
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not url or not key:
        print("::error::Configure SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY em Actions secrets. Nenhuma vaga foi alterada.")
        return 1
    day = today()
    try:
        sb = Supabase(url, key)
        rows = sb.call("/rest/v1/jobs", params={"select": "id,external_id,empresa,cargo,prazo", "source_id": "eq.editorial",
                                                "active": "eq.true", "order": "id.asc", "limit": 1000}) or []
        links = {}
        for start in range(0, len(rows), 50):
            links.update(sb.links([row["id"] for row in rows[start:start+50]]))
    except (ServiceError, ValueError) as exc:
        print(f"::error::Banco não consultado (HTTP {getattr(exc, 'status', 0)}): {key_problem(url, key) or 'tente novamente'}.")
        return 1
    results = []
    for row in rows:
        link = links.get(row["id"], "")
        state, deadline = check(row["external_id"], link, fetch, day)
        if state != OPEN:
            # Uma falha passageira não decide o destino da vaga.
            pause(5)
            state, deadline = check(row["external_id"], link, fetch, day)
        results.append((row, state, deadline))
        if state != OPEN:
            # Textos de fontes externas não podem criar comandos no log do GitHub.
            label = re.sub(r"[\r\n:%]+", " ", f"{row['empresa']} - {row['cargo']}")
            print(f"{state}: {label} ({row['external_id']})")
        pause(1)
    counts = Counter(state for _, state, _ in results)
    print(f"Conferidas {len(rows)}: " + ", ".join(f"{counts[s]} {s}" for s in (OPEN, CLOSED, UNKNOWN)) + ".")
    if not rows:
        print("::warning::Nenhuma vaga editorial ativa no banco.")
        return 0
    suspicious = counts[CLOSED] > 3 and counts[CLOSED] > MAX_CLOSED_SHARE * len(rows)
    if suspicious:
        print("::error::Encerramentos demais de uma vez; nenhuma vaga foi desativada. Confira os sites.")
    if dry:
        print("Modo de teste: nada foi alterado no banco.")
        return int(suspicious)
    failed = 0
    for row, state, deadline in results:
        if state == OPEN:
            change = {"verificada_em": day.isoformat()}
            if deadline:
                change["prazo"] = deadline
        elif state == CLOSED and not suspicious:
            change = {"active": False}
        else:
            continue
        try:
            sb.call("/rest/v1/jobs", "PATCH", change, params={"id": "eq." + row["id"]},
                    extra_headers={"Prefer": "return=minimal"})
        except ServiceError as exc:
            failed += 1
            print(f"::error::Vaga {row['external_id']} não atualizada (HTTP {exc.status}).")
    if not counts[OPEN]:
        print("::error::Nenhuma vaga pôde ser confirmada como aberta.")
    return int(bool(failed) or suspicious or not counts[OPEN])

if __name__ == "__main__":
    sys.exit(main())

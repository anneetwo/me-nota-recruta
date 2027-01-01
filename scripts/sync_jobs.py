"""Atualiza somente fontes Greenhouse autorizadas no banco; nunca faz scraping."""
import os
import re
import sys
import json
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from portal import Supabase, ServiceError, normalize, https_url

def fetch_snapshot(token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", token):
        raise ValueError("Token de fonte inválido")
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
    with urlopen(Request(url, headers={"Accept":"application/json"}), timeout=30) as response:
        data = json.load(response)
    jobs = data.get("jobs")
    total = data.get("meta",{}).get("total")
    if not isinstance(jobs,list) or not isinstance(total,int) or total != len(jobs):
        raise ValueError("Snapshot incompleto")
    return jobs

def parse_jobs(jobs):
    out, known = [], set()
    for item in jobs:
        if not isinstance(item,dict):
            raise ValueError("Vaga inválida")
        external, title, link = str(item.get("id") or ""), str(item.get("title") or "").strip(), item.get("absolute_url")
        location = item.get("location") or {}
        city = str(location.get("name") or "Não informado")
        if not external.isdigit() or not title or not https_url(link) or external in known:
            raise ValueError("Snapshot contém item inválido ou duplicado")
        known.add(external)
        # Include only explicitly Brazilian positions. Unknown geographic scope stays excluded.
        places = normalize(city)
        if not re.search(r"\b(brazil|brasil|sao paulo|rio de janeiro|belo horizonte|curitiba|porto alegre|brasilia|recife|fortaleza|salvador|campinas|florianopolis)\b", places):
            continue
        text = normalize(title + " " + city)
        mod = "Remoto" if re.search(r"\b(remote|remoto)\b",text) else "Híbrido" if re.search(r"\b(hybrid|hibrido)\b",text) else "Presencial" if re.search(r"\b(on.site|presencial)\b",text) else "Não informado"
        contract = "Estágio" if re.search(r"\b(intern|internship|estagio|estagiario|estagiaria)\b",text) else "Trainee" if "trainee" in text else "Não informado"
        # No assumption about inclusivity: only label exclusivity if explicitly stated.
        pcd = "Exclusiva para PcD" if ("exclusiv" in text and ("pcd" in text or "deficiencia" in text)) else "Não informado"
        out.append(dict(external_id=external,cargo=title,cidade=city,modalidade=mod,contrato=contract,pcd=pcd,url=link))
    return out

def main():
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        print("::error::Configure SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY em Actions secrets. Nenhuma vaga foi alterada."); return 1
    try:
        sb = Supabase(url,key)
        sources = sb.call("/rest/v1/job_sources",params={"select":"id,board_token","enabled":"eq.true","source_kind":"eq.greenhouse","limit":1000}) or []
        if not isinstance(sources, list):
            raise ValueError("Resposta inválida")
    except (ServiceError, ValueError) as exc:
        print(f"::error::Não foi possível consultar as fontes autorizadas (HTTP {getattr(exc, 'status', 0)}). Nenhuma vaga foi alterada.")
        return 1
    if not sources:
        print("::warning::Nenhuma fonte Greenhouse autorizada e habilitada. Nenhuma atualização foi feita."); return 1
    failed = 0
    for source in sources:
        try:
            rows = parse_jobs(fetch_snapshot(source["board_token"]))
            count = sb.call("/rest/v1/rpc/sync_job_source","POST",{"p_source":source["id"],"p_rows":rows})
            print(f"Fonte {source['id']}: {count} registros.")
        except Exception as exc:
            print(f"::error::Falha na fonte (tipo {type(exc).__name__}, HTTP {getattr(exc, 'status', 0)}); snapshot anterior preservado.")
            failed += 1
    return int(bool(failed))

if __name__ == "__main__":
    sys.exit(main())


"""Read-only production catalog health check: no secret, no changes to rows."""
import json
import sys
from collections import Counter
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from portal import Supabase, ServiceError, visible, SETORES, CATALOG_TARGET, is_bank
from public_config import PUBLIC_SUPABASE_URL, PUBLIC_SUPABASE_KEY

PORTAL = "https://me-nota-recruta.streamlit.app/"

def report(sb):
    rows = sb.catalog()
    ids = [r["id"] for r in rows]
    links = {}
    for offset in range(0, len(ids), 50):
        links.update(sb.links(ids[offset:offset+50]))
    counts = Counter(r["setor"] for r in rows)
    urls = [links[i] for i in ids if i in links]
    problems = {
        "ids_duplicados": len(ids)-len(set(ids)),
        "links_duplicados": len(urls)-len(set(urls)),
        "links_ausentes_ou_invalidos": len(ids)-len(urls),
        "expiradas_ou_restritas_visiveis": sum(not visible(r) or bool(r.get("premium")) for r in rows),
    }
    return {"vagas_publicas_persistidas": len(ids), "meta_total_portal": CATALOG_TARGET,
            "setores": {s: counts[s] for s in SETORES if s != "Bancos"},
            "bancos_transversal": sum(is_bank(r) for r in rows),
            "problemas": problems, "ok": not any(problems.values()),
            "limite": "Somente banco; sem catálogo temporário das APIs nem confirmação de candidatura. HTTP não comprova interface ativa."}

def portal_status(url=PORTAL):
    """O Streamlit Cloud redireciona até receber um cookie de sessão; sem guardá-lo, o acesso entra em loop."""
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    with opener.open(Request(url, headers={"User-Agent":"MeNotaRecruta-Health/1.0"}), timeout=30) as response:
        return response.status

def main():
    try:
        result = report(Supabase(PUBLIC_SUPABASE_URL, PUBLIC_SUPABASE_KEY))
    except (ServiceError, ValueError, KeyError, TypeError) as exc:
        print(f"::error::Banco não verificado ({type(exc).__name__}, HTTP {getattr(exc,'status',0)}).")
        return 1
    try:
        result["portal_http"] = portal_status()
    except Exception as exc:
        result["portal_http"] = "indisponível"
        print(f"::error::Portal não respondeu ({type(exc).__name__}, HTTP {getattr(exc,'code',0)}).")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(not result["ok"] or result["portal_http"] != 200)

if __name__ == "__main__":
    sys.exit(main())

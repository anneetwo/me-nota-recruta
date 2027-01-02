"""Smoke test da interface no ambiente Streamlit, com data dos anúncios fixa."""
import sys
from datetime import date
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from portal import public_catalog, bank_catalog, linkedin_catalog, filter_jobs, ServiceError

def job_links(at):
    return [b for b in at.get("link_button") if b.label.startswith("Ver vaga")]

def page_box(at):
    return next(s for s in at.selectbox if s.label == "Página")

def run():
    with patch("portal.today", return_value=date(2026,12,27)), \
            patch("portal.Supabase.catalog", side_effect=ServiceError()):
        # A suíte offline valida o catálogo manual, sem consultar a API externa.
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30)
        at.secrets["HIMALAYAS_ENABLED"] = False
        at.secrets["JOBICY_ENABLED"] = False
        at.secrets["REMOTIVE_ENABLED"] = False
        at.run()
        assert not at.exception
        assert "Dados e IA" in at.selectbox[0].options
        assert "Jurídico e Compliance" in at.selectbox[0].options
        assert any("Vagas disponíveis por setor" == x.label for x in at.expander)
        rows = public_catalog() + bank_catalog() + linkedin_catalog()
        assert len(job_links(at)) == 12
        assert not any("LinkedIn ·" in x.label for x in at.get("link_button"))
        at.checkbox[0].set_value(True).run()
        assert not at.exception
        assert any("14 oportunidades encontradas" in x.value for x in at.markdown)
        assert sum("Também divulgada no LinkedIn" == c.value for c in at.caption) == 12
        at.checkbox[0].set_value(False).run()
        assert at.selectbox[2].label == "Nível da vaga"
        at.selectbox[2].set_value("Júnior").run()
        assert not at.exception
        assert any(f"{len(filter_jobs(rows,nivel='Júnior'))} oportunidades encontradas" in x.value for x in at.markdown)
        at.selectbox[2].set_value("Todos").run()
        page_box(at).set_value(3).run()
        assert page_box(at).value == 3
        at.text_input[0].set_value("a").run()
        assert page_box(at).value == 1
        at.text_input[0].set_value("").run()
        assert len(job_links(at)) == 12
        at.text_input[0].set_value("dados").run()
        assert not at.exception
        assert len(job_links(at)) == min(12,len(filter_jobs(rows,search="dados")))
        at.selectbox[0].set_value("Terceiro setor").run()
        assert not at.exception
        assert len(job_links(at)) == len(filter_jobs(rows,search="dados",setor="Terceiro setor"))
        assert all("premium" not in b.label.lower() for b in at.button)
        assert all("Acesso livre" in c.value for c in at.caption if "Terceiro setor •" in c.value)
        assert not any("R$ 5,00" in x.value for x in at.markdown)
        assert not any("R$ 45" in x.value for x in at.markdown)
        assert any("Modelos de currículo" in x.value for x in at.subheader)
        assert any("Baixar modelo em Word" in x.label for x in at.get("download_button"))
        at.text_input[0].set_value("").run()
        at.selectbox[0].set_value("Bancos").run()
        assert not at.exception
        assert any("26 oportunidades encontradas" in x.value for x in at.markdown)
        assert any("Bancos •" in c.value for c in at.caption)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30)
        at.secrets["HIMALAYAS_ENABLED"] = False
        at.secrets["JOBICY_ENABLED"] = False
        at.secrets["REMOTIVE_ENABLED"] = False
        at.run()
        at.button[0].click().run()
        assert not at.exception
        assert any("Cadastro em preparação" in x.value for x in at.info)
if __name__ == "__main__":
    run()

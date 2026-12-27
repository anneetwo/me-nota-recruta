"""Smoke test da interface no ambiente Streamlit, com data dos anúncios fixa."""
from datetime import date
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

def run():
    with patch("portal.today", return_value=date(2026,12,27)):
        # A suíte offline valida o catálogo manual, sem consultar a API externa.
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        at.secrets["HIMALAYAS_ENABLED"] = False
        at.secrets["JOBICY_ENABLED"] = False
        at.run()
        assert not at.exception
        assert "Dados e IA" in at.selectbox[0].options
        assert "Jurídico e Compliance" in at.selectbox[0].options
        assert any("Vagas disponíveis por setor" == x.label for x in at.expander)
        # Três atalhos externos e doze vagas por página.
        assert len(at.get("link_button")) == 15
        assert at.selectbox[2].label == "Nível da vaga"
        at.selectbox[2].set_value("Júnior").run()
        assert not at.exception
        assert any("7 oportunidades encontradas" in x.value for x in at.markdown)
        at.selectbox[2].set_value("Todos").run()
        assert len(at.get("link_button")) == 15
        at.text_input[0].set_value("dados").run()
        assert not at.exception
        assert len(at.get("link_button")) == 12
        at.selectbox[0].set_value("Terceiro setor").run()
        assert not at.exception
        assert len(at.get("link_button")) == 4
        assert all("premium" not in b.label.lower() for b in at.button)
        assert all("Acesso livre" in c.value for c in at.caption if "Terceiro setor •" in c.value)
        assert not any("R$ 5,00" in x.value for x in at.markdown)
        assert any("R$ 45" in x.value for x in at.markdown)
        at.text_input[0].set_value("").run()
        at.selectbox[0].set_value("Bancos").run()
        assert not at.exception
        assert any("34 oportunidades encontradas" in x.value for x in at.markdown)
        assert any("Bancos •" in c.value for c in at.caption)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        at.secrets["HIMALAYAS_ENABLED"] = False
        at.secrets["JOBICY_ENABLED"] = False
        at.run()
        at.button[0].click().run()
        assert not at.exception
        assert any("Cadastro em preparação" in x.value for x in at.info)
if __name__ == "__main__":
    run()

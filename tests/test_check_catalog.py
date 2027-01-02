import unittest
from datetime import date
from unittest.mock import Mock
from scripts.check_catalog import report

class CheckCatalogTest(unittest.TestCase):
    def test_missing_duplicate_and_premium(self):
        sb = Mock()
        sb.catalog.return_value = [
            dict(id="1", setor="Saúde", verificada_em=date.today().isoformat()),
            dict(id="2", setor="Saúde", premium=True, verificada_em=date.today().isoformat()),
            dict(id="3", setor="Educação", verificada_em=date.today().isoformat()),
        ]
        sb.links.return_value = {"1": "https://example.com/1", "2": "https://example.com/1"}
        r = report(sb)
        self.assertFalse(r["ok"])
        self.assertEqual(r["problemas"]["links_duplicados"], 1)
        self.assertEqual(r["problemas"]["links_ausentes_ou_invalidos"], 1)
        self.assertEqual(r["problemas"]["expiradas_ou_restritas_visiveis"], 1)
        self.assertEqual(r["setores"]["Saúde"], 2)

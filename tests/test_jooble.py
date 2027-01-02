import unittest
from datetime import date
from jooble import clean, fetch_catalog

def job(i=1, **updates):
    return dict(dict(id=i, title="Analista de dados", company="Empresa Exemplo",
                     location="São Paulo", link=f"https://br.jooble.org/jdp/{i}"), **updates)

class JoobleTest(unittest.TestCase):
    def test_public_and_sector(self):
        row = clean(job(title="Assistente social", company="CIEE"), date(2026,12,27))
        self.assertEqual(row["setor"], "Terceiro setor")
        self.assertFalse(row["premium"])
        self.assertEqual(row["pcd"], "Não informado")
        self.assertIsNone(clean(job(link="https://unrelated.example.com/"), date(2026,12,27)))

    def test_dedup_and_limit(self):
        calls = []
        def mock(key, keywords, page):
            calls.append(page)
            return [job(1), job(2), job(3, title="Professor")]
        results, status = fetch_catalog("mock", target=3, request_limit=3, fetch=mock)
        self.assertEqual(len(results), 2)
        self.assertEqual(len(calls), 3)
        self.assertEqual(status, "parcial")

    def test_goal_2000_with_sufficient_unique_results(self):
        calls = []
        def mock(*_):
            calls.append(1)
            return [job(len(calls)*100+i, company=f"Empresa {len(calls)*100+i}") for i in range(50)]
        rows, status = fetch_catalog("mock", fetch=mock)
        self.assertEqual(len(rows), 2000)
        self.assertEqual(len(calls), 40)
        self.assertEqual(status, "ok")

    def test_diverse_sectors(self):
        for title, expected in (("Enfermeira", "Saúde"), ("Analista de logística", "Logística e Operações"),
                                ("Operador de produção", "Indústria"), ("Corretor de imóveis", "Imobiliário"),
                                ("Analista de dados", "Dados e IA"), ("Advogado", "Jurídico e Compliance")):
            self.assertEqual(clean(job(title=title), date(2026,12,27))["setor"], expected)

    def test_no_key_no_requests(self):
        self.assertEqual(fetch_catalog("", fetch=lambda *_: self.fail()), ([], "ok"))

    def test_failure_keeps_prior_results(self):
        calls = []
        def mock(*_):
            calls.append(1)
            if len(calls)>1:
                raise TimeoutError()
            return [job()]
        rows, status = fetch_catalog("mock", fetch=mock)
        self.assertEqual(len(rows),1)
        self.assertEqual(status,"indisponível")

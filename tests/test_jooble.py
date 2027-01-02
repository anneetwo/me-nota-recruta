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

    def test_daily_goal_with_sufficient_unique_results(self):
        calls = []
        def mock(*_):
            calls.append(1)
            return [job(len(calls)*100+i, company=f"Empresa {len(calls)*100+i}") for i in range(50)]
        rows, status = fetch_catalog("mock", fetch=mock)
        self.assertEqual(len(rows), 4500)
        self.assertEqual(len(calls), 90)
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

class JoobleBackgroundTest(unittest.TestCase):
    def test_daily_quota_loader_and_cities(self):
        from himalayas import CatalogLoader, merge_catalog
        from jooble import fetch_background, CYCLE_SECONDS, KEEP_SECONDS
        calls = []
        def fetch(key, keywords, page):
            calls.append(page)
            n = len(calls) * 100
            return [dict(id=str(n+i), title="Vendedor", company="Loja", location=f"Cidade {n+i}",
                         link=f"https://br.jooble.org/desc/{n+i}") for i in range(50)]
        rows, state = fetch_background("x", fetch=fetch, pause=lambda s: None, now=lambda: 1000)
        self.assertLessEqual(len(calls), 90)
        self.assertEqual((len(rows), state), (4500, "pronto"))
        self.assertEqual(len(merge_catalog([], rows)), 4500)
        self.assertEqual(len(merge_catalog([], rows + [dict(rows[0], id="jooble-x", url="https://br.jooble.org/desc/x")])), 4500)
        self.assertEqual(len(merge_catalog([dict(rows[0], id="e", url="https://e.com", fonte="Editorial")], rows)), 1)
        clock = [1000]
        loader = CatalogLoader("x", fetcher=lambda key, progress: (rows, "pronto"), clock=lambda: clock[0],
                               ttl=CYCLE_SECONDS, max_age=KEEP_SECONDS)
        loader.rows, loader.state, loader.started = rows, "pronto", 1000
        clock[0] = 1000 + 23*3600
        self.assertEqual(len(loader.snapshot()[0]), 4500)
        self.assertEqual(loader.started, 1000)

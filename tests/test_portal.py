import unittest
from datetime import date
from portal import public_catalog, filter_jobs, visible, https_url
from scripts.sync_jobs import parse_jobs

class PortalTest(unittest.TestCase):
    def setUp(self):
        self.rows = public_catalog(date(2026,12,27))
    def test_initial_catalog(self):
        self.assertEqual(len(self.rows),27)
        self.assertTrue(all(not job['premium'] for job in self.rows))
        self.assertTrue({'Tecnologia','Financeiro','Administrativo','Educação','Terceiro setor'}.issubset({r['setor'] for r in self.rows}))
    def test_filters(self):
        self.assertEqual(len(filter_jobs(self.rows, search="estagio financeiro")),2)
        self.assertEqual(len(filter_jobs(self.rows, modalidade="Remoto", pcd="Inclusivas e exclusivas")),1)
        self.assertEqual(len(filter_jobs(self.rows, pcd="Exclusivas")),1)
    def test_terceiro_setor(self):
        rows = filter_jobs(self.rows, setor="Terceiro setor")
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({r["id"] for r in rows}), 14)
        self.assertTrue(all(not r["premium"] for r in rows))
        self.assertEqual(len(filter_jobs(rows, search="dados")), 1)
    def test_freshness_and_deadline(self):
        self.assertEqual(public_catalog(date(2027,1,4)),[])
        self.assertFalse(visible(dict(verificada_em="2026-12-27",prazo="2026-12-26"),date(2026,12,27)))
    def test_urls(self):
        self.assertFalse(https_url("javascript:alert(1)"))
        self.assertFalse(https_url("https://a:b@somewhere.com"))
        self.assertTrue(https_url("https://examples.com/jobs"))
    def test_parse_sources(self):
        good = dict(id=42,title="Data Analyst - Remote",location={"name":"Brazil"},absolute_url="https://jobs.example.com/42")
        other = dict(id=43,title="Data Analyst",location={"name":"London"},absolute_url="https://jobs.example.com/43")
        result = parse_jobs([good,other])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["modalidade"],"Remoto")
        with self.assertRaises(ValueError): parse_jobs([good,good])
        with self.assertRaises(ValueError): parse_jobs([dict(good,absolute_url="http://example.com")])

if __name__ == "__main__":
    unittest.main()

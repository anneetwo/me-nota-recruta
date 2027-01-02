import unittest
from datetime import date
from portal import public_catalog, filter_jobs, visible, https_url, FOCO_NIVEIS, job_levels, linkedin_search_url, bank_catalog, linkedin_catalog, is_bank
from urllib.parse import urlparse, parse_qs
from scripts.sync_jobs import parse_jobs

class PortalTest(unittest.TestCase):
    def setUp(self):
        self.rows = public_catalog(date(2026,12,27))
    def test_initial_catalog(self):
        self.assertEqual(len(self.rows),26)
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
        self.assertEqual(public_catalog(date(2027,1,9)),[])
        self.assertFalse(visible(dict(verificada_em="2026-12-27",prazo="2026-12-26"),date(2026,12,27)))
    def test_seniority(self):
        self.assertEqual(job_levels("Analista Jr."), ["Júnior"])
        self.assertEqual(job_levels("Analista PL"), ["Pleno"])
        self.assertEqual(job_levels("Analista Sr"), ["Sênior"])
        self.assertEqual(job_levels("Engineer", source_levels=["Mid-level", "Senior"]), ["Pleno","Sênior"])
        self.assertEqual(job_levels("Intern", source_levels=["Entry-level"]), ["Outros níveis"])
        self.assertEqual(job_levels("Analista", source_levels=["Manager"]), ["Outros níveis"])
        self.assertEqual(job_levels("Analista"), ["Não informado"])
        self.assertEqual(len(filter_jobs(self.rows, nivel=FOCO_NIVEIS)), 4)
        self.assertEqual(len(filter_jobs(self.rows, nivel="Júnior")), 2)
        self.assertEqual(len(filter_jobs(self.rows, nivel="Pleno")), 1)
        self.assertEqual(len(filter_jobs(self.rows, nivel="Sênior", setor="Terceiro setor")), 1)
    def test_banks(self):
        banks = bank_catalog(date(2026,12,27))
        self.assertEqual(len(banks),26)
        self.assertEqual(len({r["id"] for r in banks}),26)
        self.assertEqual(len({r["empresa"] for r in banks}),6)
        self.assertTrue(all(is_bank(r) and not r["premium"] for r in banks))
        self.assertEqual(len(filter_jobs(self.rows+banks,setor="Bancos",nivel=FOCO_NIVEIS)),26)
        self.assertEqual(len(filter_jobs(banks,setor="Bancos",nivel="Júnior")),4)
        self.assertTrue(filter_jobs(banks,setor="Tecnologia"))
        self.assertFalse(is_bank({"empresa":"Banco de Talentos"}))
        self.assertEqual(bank_catalog(date(2027,1,9)),[])
    def test_linkedin_editorial(self):
        new = linkedin_catalog(date(2026,12,27))
        self.assertEqual(len(new),8)
        rows = new + self.rows + bank_catalog(date(2026,12,27))
        selected = [r for r in rows if r.get("tambem_linkedin") == "sim"]
        self.assertEqual(len(selected),14)
        self.assertEqual(len({r["id"] for r in selected}),14)
        self.assertEqual(len(filter_jobs(selected,nivel=FOCO_NIVEIS)),14)
        self.assertTrue(all(not r["premium"] and "linkedin.com" not in r["url"] and r["fonte"].startswith("Carreiras ") for r in selected))
        self.assertEqual(linkedin_catalog(date(2027,1,9)),[])
    def test_linkedin_link(self):
        p = urlparse(linkedin_search_url("Pleno", "Analista", "Financeiro", "São Paulo"))
        self.assertEqual(p.hostname, "www.linkedin.com")
        self.assertEqual(p.path, "/jobs/search/")
        self.assertEqual(parse_qs(p.query), {"keywords":["Analista Financeiro Pleno"],"location":["São Paulo"]})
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

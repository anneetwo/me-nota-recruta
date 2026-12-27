import unittest
from io import BytesIO
from docx import Document
from portal import SETORES
from resume_models import AREAS, LEVELS, recommend, for_job, build_docx

class ResumeModelTests(unittest.TestCase):
    def test_every_sector_and_level(self):
        self.assertEqual(set(AREAS), set(SETORES))
        for area in SETORES:
            for level in LEVELS:
                model = recommend(area, area, level)
                doc = Document(BytesIO(build_docx(model)))
                text = "\n".join(p.text for p in doc.paragraphs)
                for section in ("[Nome completo]", "Resumo Profissional", "Experiência Profissional", "Formação Acadêmica", "Competências Técnicas", "Projetos", "Idiomas"):
                    self.assertIn(section, text)
                self.assertTrue(all(hint in text for hint in model["skills"]))
    def test_job_title_overrides_sector(self):
        row = {"cargo": "Analytics Engineer Júnior", "setor": "Bancos"}
        model = for_job(row)
        self.assertEqual(model["nivel"], "Júnior")
        self.assertIn("SQL", model["skills"])
    def test_no_made_up_seniority(self):
        self.assertEqual(for_job({"cargo":"Analista de Marketing", "setor":"Marketing"})["nivel"],"Não informado")

import unittest
from datetime import datetime, timezone
from jobicy import clean, fetch_catalog
from himalayas import merge_catalog
NOW = datetime(2026,12,27,12,tzinfo=timezone.utc).timestamp()
def example(i=1, **updates):
    row = dict(id=i,url=f"https://jobicy.com/jobs/{i}-job",jobTitle="Senior Product Designer",
               companyName=f"Employer {i}",jobIndustry=["Creative & Design"],jobTypeSlugs=["full-time"],
               jobLevelSlugs=["senior"],jobGeo="Anywhere",pubDate="2026-12-26T17:25:58Z",
               expiryDate=None)
    row.update(updates)
    return row

class JobicyTest(unittest.TestCase):
    def test_clean(self):
        row=clean(example(),NOW)
        self.assertEqual(row["setor"],"Design e Criatividade")
        self.assertEqual(row["url"],example()["url"])
        self.assertEqual(row["niveis"],["Sênior"])
        self.assertFalse(row["premium"])
        self.assertEqual(row["prazo"],"")
        self.assertTrue(row["expira_epoch"]>NOW)
    def test_reject_bad_postings(self):
        for changes in (dict(jobGeo="USA"),dict(jobTypeSlugs=["internship"]),
                        dict(jobLevelSlugs=["director"],jobTitle="Director"),
                        dict(url="https://other.example/jobs/a"),
                        dict(expiryDate="2026-12-26T00:00:00Z"),dict(pubDate="2026-11-01T00:00:00Z")):
            self.assertIsNone(clean(example(**changes),NOW))
        self.assertIsNotNone(clean(example(jobGeo="LATAM"),NOW))
        self.assertEqual(clean(example(jobLevelSlugs=["midweight"]),NOW)["niveis"],["Pleno"])
    def test_cursor_and_dedup(self):
        def mock(cursor):
            if cursor is None:
                return {"jobs":[example(1),example(1),example(2)],"nextCursor":"opaque-token"}
            self.assertEqual(cursor,"opaque-token")
            return {"jobs":[example(2),example(3)],"nextCursor":None}
        rows,status=fetch_catalog(fetch=mock,pause=lambda n:None,now=lambda:NOW)
        self.assertEqual(len(rows),3)
        self.assertEqual(status,"pronto")
        overlap=dict(rows[0], id="himalayas-other", url="https://himalayas.app/example", fonte="Himalayas")
        self.assertEqual(len(merge_catalog(rows,[overlap])),3)
    def test_wrong_cursor(self):
        rows,status=fetch_catalog(fetch=lambda cursor:{"jobs":[example()],"nextCursor":"same"},pause=lambda n:None,now=lambda:NOW)
        self.assertEqual(status,"parcial")
        self.assertEqual(len(rows),1)

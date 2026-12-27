import unittest
from datetime import datetime, timezone
from himalayas import clean, fetch_catalog, merge_catalog

NOW = datetime(2026,12,27,tzinfo=timezone.utc).timestamp()
def example(i=1, **updates):
    job = dict(title="Data analyst", companyName=f"Empresa {i}",
               guid=f"https://himalayas.app/companies/example/jobs/{i}",
               applicationLink=f"https://himalayas.app/companies/example/jobs/{i}?ref=feed",
               locationRestrictions=["Brazil"], timezoneRestrictions=[-3],
               categories=["Data"], parentCategories=["Technology"], employmentType="Full Time", expiryDate=NOW+86400)
    job.update(updates)
    return job

class HimalayasTests(unittest.TestCase):
    def test_public_link_and_category(self):
        row = clean(example(),NOW)
        self.assertEqual(row["url"],example()["applicationLink"])
        self.assertFalse(row["premium"])
        self.assertEqual(row["setor"],"Tecnologia")
        self.assertEqual(row["modalidade"],"Remoto")
        self.assertEqual(row["pcd"],"Não informado")
    def test_geo_expiry_and_unpaid(self):
        for invalid in (dict(locationRestrictions=["US"]),dict(timezoneRestrictions=[3]),
                        dict(expiryDate=NOW-1),dict(employmentType="Volunteer"),
                        dict(applicationLink="https://example.org"),dict(locationRestrictions=None)):
            self.assertIsNone(clean(example(**invalid),NOW))
        self.assertIsNotNone(clean(example(locationRestrictions=[],timezoneRestrictions=[]),NOW))
    def test_1000_and_dedup(self):
        def mock(page,key):
            return [example(i) for i in range((page-1)*20,page*20)]
        rows,status=fetch_catalog(fetch=mock,pause=lambda n:None,now=lambda:NOW)
        self.assertEqual(len(rows),1000)
        self.assertEqual(status,"pronto")
        self.assertEqual(len(merge_catalog([rows[0]],rows)),1000)
    def test_partial_failure(self):
        def mock(page,key):
            if page>1:
                raise TimeoutError()
            return [example(),example(),example(2)]
        rows,status=fetch_catalog(fetch=mock,pause=lambda n:None,now=lambda:NOW)
        self.assertEqual(len(rows),2)
        self.assertEqual(status,"parcial")

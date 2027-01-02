import unittest
from datetime import datetime, timezone
from remotive import clean, fetch_catalog

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp()
def job(**changes):
    data = dict(id=1, title="Senior Nurse", company_name="Example",
                url="https://remotive.com/remote-jobs/medical/nurse-1",
                category="Medical", candidate_required_location="Worldwide",
                publication_date="2026-12-29T12:00:00", job_type="full_time")
    data.update(changes); return data

class RemotiveTest(unittest.TestCase):
    def test_eligible(self):
        self.assertEqual(clean(job(), NOW)["setor"], "Saúde")
        self.assertEqual(clean(job(candidate_required_location="Brazil"), NOW)["fonte"], "Remotive")
        self.assertIsNone(clean(job(candidate_required_location="US only"), NOW))
        self.assertIsNone(clean(job(candidate_required_location="Worldwide except Brazil"), NOW))
        self.assertIsNone(clean(job(url="https://example.com/job"), NOW))
        self.assertIsNone(clean(job(publication_date="2027-02-01T00:00:00"), NOW))

    def test_complete_snapshot_dedup(self):
        items = [job(), job(id=2), job(id=3, title="Data Scientist")]
        rows, state = fetch_catalog(fetch=lambda: {"job-count": len(items), "jobs": items}, now=lambda: NOW)
        self.assertEqual(len(rows), 2)
        self.assertEqual(state, "pronto")
        self.assertEqual(fetch_catalog(fetch=lambda: {"job-count": 10, "jobs": items}), ([], "indisponível"))
        self.assertEqual(fetch_catalog(fetch=lambda: {"job-count": 0, "jobs": []}), ([], "pronto"))

import os
import unittest
from unittest.mock import patch
from portal import Supabase, ServiceError, combine_editorial_and_db, https_url
from himalayas import CatalogLoader, classify
from scripts.sync_jobs import main

class StabilityTests(unittest.TestCase):
    def test_duplicate_editorial_uses_db_metadata(self):
        local = [{"id": "gupy-1", "url": "https://example.com/1"}, {"id": "gupy-2"}]
        db = [{"id": "uuid-1", "external_id": "gupy-1", "source_id": "editorial",
               "tambem_linkedin": "sim"}]
        self.assertEqual(combine_editorial_and_db(local, db), [local[1], db[0]])

    def test_catalog_selects_linkedin_and_editorial_id(self):
        sb = Supabase("https://example.com", "fake")
        with patch.object(sb, "call", return_value=[]) as call:
            self.assertEqual(sb.catalog(), [])
            fields = call.call_args.kwargs["params"]["select"].split(",")
            self.assertTrue({"source_id", "external_id", "tambem_linkedin"}.issubset(fields))

    def test_invalid_catalog_response(self):
        sb = Supabase("https://example.com", "fake")
        with patch.object(sb, "call", return_value={"error": "bad response"}):
            with self.assertRaises(ServiceError):
                sb.catalog()

    def test_bad_url_and_categories(self):
        self.assertFalse(https_url(123))
        self.assertFalse(https_url([]))
        self.assertEqual(classify({"title":"Data analyst","categories":"Data","parentCategories":42}), "Dados e IA")

    def test_previous_snapshot_preserved_when_fetch_fails(self):
        old = {"id":"old", "empresa":"Empresa", "cargo":"Analista", "expira_epoch":1000, "consultada_epoch":100}
        loader = CatalogLoader(fetcher=lambda *args, **kwargs: ([], "indisponível"), clock=lambda:200)
        loader.previous = [old]
        loader._refresh()
        self.assertEqual(loader.rows, [old])
        self.assertEqual(loader.state, "indisponível")

    def test_missing_credentials_fails_without_write(self):
        with patch.dict(os.environ, {}, clear=True), patch("scripts.sync_jobs.Supabase") as sb:
            self.assertEqual(main(), 1)
            sb.assert_not_called()

    def test_no_authorized_source_fails_without_write(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "https://example.com", "SUPABASE_SERVICE_ROLE_KEY": "fake"}, clear=True), patch("scripts.sync_jobs.Supabase") as sb:
            sb.return_value.call.return_value = []
            self.assertEqual(main(), 1)
            self.assertEqual(sb.return_value.call.call_count, 1)

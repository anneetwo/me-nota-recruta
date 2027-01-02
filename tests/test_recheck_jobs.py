import json
import os
import unittest
from datetime import date
from unittest.mock import patch
from scripts import recheck_jobs as rj

DAY = date(2027, 1, 2)
def gupy(**job):
    data = {"props": {"pageProps": {"job": dict(dict(id=10, status="published", registerEndDate="2027-02-01"), **job)}}}
    return 200, f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'

class RecheckTest(unittest.TestCase):
    def state(self, url, reply, ident="gupy-10"):
        def fetch(_):
            if isinstance(reply, Exception):
                raise reply
            return reply
        return rj.check(ident, url, fetch, DAY)

    def test_gupy(self):
        url = "https://empresa.gupy.io/jobs/10"
        self.assertEqual(self.state(url, gupy()), (rj.OPEN, "2027-02-01"))
        self.assertEqual(self.state(url, gupy(registerEndDate="2027-01-02"))[0], rj.OPEN)
        self.assertEqual(self.state(url, gupy(registerEndDate="2027-01-01"))[0], rj.CLOSED)
        self.assertEqual(self.state(url, gupy(status="closed"))[0], rj.CLOSED)
        for reply in (gupy(id=11), gupy(status="draft"), (200, "<html></html>"), (404, ""), TimeoutError()):
            self.assertEqual(self.state(url, reply)[0], rj.UNKNOWN)

    def test_boards(self):
        for url in ("https://job-boards.greenhouse.io/c6bank/jobs/7", "https://jobs.lever.co/bv/7"):
            self.assertEqual(self.state(url, (200, '{"id": "7"}' if "greenhouse" in url else '<a href="/bv/7/apply">'))[0], rj.OPEN)
            self.assertEqual(self.state(url, (404, ""))[0], rj.CLOSED)
            self.assertEqual(self.state(url, (200, "bloqueado"))[0], rj.UNKNOWN)
        url = "https://jobs.ashbyhq.com/nubank/a"
        self.assertEqual(self.state(url, (200, '{"jobs": [{"id": "a"}]}'))[0], rj.OPEN)
        self.assertEqual(self.state(url, (200, '{"jobs": [{"id": "b"}]}'))[0], rj.CLOSED)
        self.assertEqual(self.state(url, (200, '{"jobs": []}'))[0], rj.UNKNOWN)
        self.assertEqual(self.state("https://outro.example.com/1", (404, ""))[0], rj.UNKNOWN)

    def run_main(self, states, dry="false"):
        rows = [dict(id=str(i), external_id=f"gupy-{i}", empresa="E", cargo="C", prazo=None) for i in range(len(states))]
        env = {"SUPABASE_URL": "https://p.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_x", "DRY_RUN": dry}
        with patch.dict(os.environ, env), patch.object(rj, "Supabase") as client, patch.object(rj, "today", return_value=DAY), \
                patch.object(rj, "check", side_effect=[(s, None) for s in states for _ in range(1 if s == rj.OPEN else 2)]):
            sb = client.return_value
            sb.call.return_value, sb.links.return_value = rows, {}
            code = rj.main(pause=lambda _: None)
            return code, [(c.kwargs["params"]["id"], c.args[2]) for c in sb.call.call_args_list if "PATCH" in c.args]

    def test_updates(self):
        states = [rj.OPEN, rj.CLOSED, rj.UNKNOWN]
        self.assertEqual(self.run_main(states), (0, [("eq.0", {"verificada_em": "2027-01-02"}), ("eq.1", {"active": False})]))
        self.assertEqual(self.run_main(states, dry="true"), (0, []))

    def test_mass_closing_is_not_trusted(self):
        code, changes = self.run_main([rj.OPEN] + [rj.CLOSED] * 9)
        self.assertEqual((code, len(changes)), (1, 1))

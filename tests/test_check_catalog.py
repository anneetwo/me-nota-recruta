import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import Mock
from portal import today
from scripts.check_catalog import portal_status, report

class CheckCatalogTest(unittest.TestCase):
    def test_missing_duplicate_and_premium(self):
        sb = Mock()
        sb.catalog.return_value = [
            dict(id="1", setor="Saúde", verificada_em=today().isoformat()),
            dict(id="2", setor="Saúde", premium=True, verificada_em=today().isoformat()),
            dict(id="3", setor="Educação", verificada_em=today().isoformat()),
        ]
        sb.links.return_value = {"1": "https://example.com/1", "2": "https://example.com/1"}
        r = report(sb)
        self.assertFalse(r["ok"])
        self.assertEqual(r["problemas"]["links_duplicados"], 1)
        self.assertEqual(r["problemas"]["links_ausentes_ou_invalidos"], 1)
        self.assertEqual(r["problemas"]["expiradas_ou_restritas_visiveis"], 1)
        self.assertEqual(r["setores"]["Saúde"], 2)

    def test_portal_status_keeps_session_cookie(self):
        class Gate(BaseHTTPRequestHandler):
            def do_GET(self):
                if "sessao=1" in (self.headers.get("Cookie") or ""):
                    self.send_response(200)
                else:
                    self.send_response(303)
                    if self.path == "/login":
                        self.send_header("Set-Cookie", "sessao=1; Path=/")
                    self.send_header("Location", "/" if self.path == "/login" else "/login")
                self.end_headers()
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Gate)
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            self.assertEqual(portal_status(f"http://127.0.0.1:{server.server_port}/"), 200)
        finally:
            server.shutdown()
            server.server_close()

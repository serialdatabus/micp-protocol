"""Testes da própria suite: o verificador também tem de ser verificado.

Sobe um servidor falso em memória, com dois modos: um conforme, outro com
defeitos conhecidos. A suite tem de dar tudo verde no primeiro e apanhar
cada defeito no segundo.
"""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from micp_conformance.contexto import Contexto
from micp_conformance.verificacoes import VERIFICACOES_SERVIDOR

TOKEN = "micp_teste_000000000000"
CATALOGO = {
    "micp": "0.3",
    "integrations": [
        {"integration": "gmail", "description": "Mail.", "accounts": [{"account": "elizeu", "methods": 1}]}
    ],
}
DETALHE = {
    "micp": "0.3",
    "integration": "gmail",
    "accounts": [
        {
            "account": "elizeu",
            "methods": [
                {
                    "name": "gmail.elizeu.send",
                    "description": "Send a message.",
                    "input": {"to": {"type": "email", "required": True}},
                    "output": {"sent": {"type": "boolean"}},
                }
            ],
        }
    ],
}


class _Handler(BaseHTTPRequestHandler):
    defeitos = set()

    def log_message(self, fmt, *a):
        pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        d = self.defeitos
        auth = self.headers.get("Authorization") or ""
        if auth != "Bearer " + TOKEN and "sem_auth" not in d:
            return self._json(401, {"error": {"code": "unauthorized", "message": "bad token"}})
        if self.path == "/v1/discovery/integrations":
            cat = json.loads(json.dumps(CATALOGO))
            if "sem_contagem" in d:
                cat["integrations"][0]["accounts"][0].pop("methods")
            if "expoe_endpoint" in d:
                cat["integrations"][0]["endpoint"] = "https://api.gmail.com"
            if "versao_errada" in d:
                cat["micp"] = "0.2"
            return self._json(200, cat)
        if self.path.startswith("/v1/discovery/integrations/gmail"):
            det = json.loads(json.dumps(DETALHE))
            if "expoe_endpoint" in d:
                det["accounts"][0]["methods"][0]["transport"] = "smtp"
            return self._json(200, det)
        if self.path.startswith("/v1/discovery/integrations/"):
            return self._json(200, {"micp": "0.3", "accounts": []})
        return self._json(404, {"error": "não encontrada"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        corpo = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/v1/call/gmail.elizeu.send":
            if not (corpo.get("input") or {}).get("to"):
                return self._json(400, {"ok": False, "error": {"code": "invalid_input", "field": "to"}})
            return self._json(200, {"ok": True, "output": {"sent": True}})
        if self.path.startswith("/v1/call/gmail.elizeu.nao_existe"):
            return self._json(404, {"ok": False, "error": {"code": "unknown_method"}})
        return self._json(404, {"ok": False, "error": {"code": "unknown_method"}})


class TesteSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), _Handler)
        cls.url = "http://127.0.0.1:%d" % cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def corre(self):
        ctx = Contexto(self.url, token=TOKEN, outra_conta="outra")
        out = []
        for ident, spec, fn, perigoso in VERIFICACOES_SERVIDOR:
            ok, detalhe = fn(ctx)
            out.append((ident, ok, detalhe))
        return out

    def test_servidor_conforme_passa(self):
        _Handler.defeitos = set()
        for ident, ok, detalhe in self.corre():
            self.assertTrue(ok, "%s falhou num servidor conforme: %s" % (ident, detalhe))

    def test_apanha_versao_errada(self):
        _Handler.defeitos = {"versao_errada"}
        falhas = [i for i, ok, _ in self.corre() if not ok]
        self.assertIn("server-02-discovery-shape", falhas)

    def test_apanha_endpoint_exposto(self):
        _Handler.defeitos = {"expoe_endpoint"}
        falhas = [i for i, ok, _ in self.corre() if not ok]
        self.assertIn("server-04-no-internals", falhas)

    def test_apanha_contagem_em_falta(self):
        _Handler.defeitos = {"sem_contagem"}
        falhas = [i for i, ok, _ in self.corre() if not ok]
        self.assertIn("server-03-account-counts", falhas)


if __name__ == "__main__":
    unittest.main()

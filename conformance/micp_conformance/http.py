"""Cliente HTTP mínimo, sem dependências. Só o que a suite precisa."""

import json
import socket
import urllib.error
import urllib.request

TIMEOUT = 15


class Resposta:
    def __init__(self, status, headers, body, erro=None):
        self.status = status
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}
        self.body = body
        self.erro = erro

    @property
    def json(self):
        try:
            return json.loads(self.body)
        except Exception:
            return None

    @property
    def texto(self):
        return self.body or ""


def pedido(metodo, url, token=None, corpo=None):
    dados = None
    headers = {"Accept": "application/json", "User-Agent": "micp-conformance/0.3"}
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token

    req = urllib.request.Request(url, data=dados, headers=headers, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return Resposta(r.status, dict(r.headers), r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return Resposta(e.code, dict(e.headers or {}), e.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
        return Resposta(0, {}, "", erro=str(e))


def junta(base, caminho):
    return base.rstrip("/") + caminho

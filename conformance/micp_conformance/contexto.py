"""Contexto: o que cada verificação precisa para correr."""

from . import http
from .verificacoes import NOME_VALIDO


class Contexto:
    def __init__(self, url, token=None, outra_conta=None, trace=None, verboso=False):
        self.url = url
        self.token = token
        self.outra_conta = outra_conta
        self.trace = trace
        self.verboso = verboso
        self._catalogo = None

    def get(self, caminho, token="__usa__"):
        t = self.token if token == "__usa__" else token
        r = http.pedido("GET", http.junta(self.url, caminho), token=t)
        if self.verboso:
            print("   GET %s -> %s" % (caminho, r.status))
        return r

    def post(self, caminho, corpo, token="__usa__"):
        t = self.token if token == "__usa__" else token
        r = http.pedido("POST", http.junta(self.url, caminho), token=t, corpo=corpo)
        if self.verboso:
            print("   POST %s -> %s" % (caminho, r.status))
        return r

    # ---------------------------------------------------------------- catálogo
    def catalogo(self):
        if self._catalogo is None:
            self._catalogo = self.get("/v1/discovery/integrations").json or {}
        return self._catalogo

    def metodos(self):
        """Lista de nomes completos, lidos do segundo nível."""
        if not self.token:
            return []
        nomes = []
        for i in self.catalogo().get("integrations", []) or []:
            integ = i.get("integration")
            r = self.get("/v1/discovery/integrations/" + str(integ))
            for a in (r.json or {}).get("accounts", []) or []:
                for m in a.get("methods", []) or []:
                    if m.get("name"):
                        nomes.append(str(m["name"]))
        return nomes

    def metodo_qualquer(self):
        ms = self.metodos()
        return ms[0] if ms else None

    def metodo_com_campo_obrigatorio(self):
        """Devolve (nome do método, lista de campos obrigatórios).

        O servidor pode nomear qualquer um deles em falta: o contrato é dizer
        qual o campo, não qual o primeiro que ele verificou.
        """
        if not self.token:
            return None, []
        for i in self.catalogo().get("integrations", []) or []:
            integ = i.get("integration")
            r = self.get("/v1/discovery/integrations/" + str(integ))
            for a in (r.json or {}).get("accounts", []) or []:
                for m in a.get("methods", []) or []:
                    campos = [c for c, d in (m.get("input") or {}).items()
                              if isinstance(d, dict) and d.get("required")]
                    if campos:
                        return str(m["name"]), campos
        return None, []

"""Linha de comando.

  micp-conformance list
  micp-conformance server --url https://... --token *** [--account outra] [--no-side-effects]
  micp-conformance client --trace trace.jsonl
  micp-conformance all    --url ... --token *** --trace trace.jsonl
"""

import argparse
import json
import os
import sys

from . import report
from .contexto import Contexto
from .verificacoes import VERIFICACOES_CLIENTE, VERIFICACOES_SERVIDOR

VERSAO = "0.3.0"


def _corre(contexto, definicoes, lado_perigoso):
    out = []
    for ident, spec, fn, perigoso in definicoes:
        if perigoso and lado_perigoso:
            out.append({"id": ident, "ok": True, "detalhe": "saltado (--no-side-effects)", "spec": spec})
            continue
        try:
            ok, detalhe = fn(contexto)
        except Exception as e:  # uma verificação nunca derruba a suite
            ok, detalhe = False, "excepção: %s" % str(e)[:90]
        out.append({"id": ident, "ok": bool(ok), "detalhe": detalhe, "spec": spec})
    return out


def _trace(caminho):
    if not caminho:
        return None
    linhas = []
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if not linha:
                continue
            try:
                linhas.append(json.loads(linha))
            except Exception:
                pass
    return linhas


def main(argv=None):
    p = argparse.ArgumentParser(prog="micp-conformance", description="Verifica se um servidor ou cliente MICP cumpre a especificação 0.3.")
    p.add_argument("--version", action="version", version="micp-conformance " + VERSAO)
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("list", help="lista as verificações")

    s = sub.add_parser("server", help="verifica um servidor")
    s.add_argument("--url", required=True)
    s.add_argument("--token", default=os.environ.get("MICP_TOKEN"))
    s.add_argument("--account", help="outra conta do mesmo token, para o teste de isolamento")
    s.add_argument("--no-side-effects", action="store_true", help="salta as verificações que fazem chamadas")
    s.add_argument("--json", action="store_true")
    s.add_argument("--verbose", action="store_true")
    s.add_argument("--no-color", action="store_true")

    c = sub.add_parser("client", help="verifica um cliente pelo trace")
    c.add_argument("--trace", required=True)
    c.add_argument("--json", action="store_true")
    c.add_argument("--no-color", action="store_true")

    a = sub.add_parser("all", help="servidor e cliente")
    a.add_argument("--url", required=True)
    a.add_argument("--token", default=os.environ.get("MICP_TOKEN"))
    a.add_argument("--trace")
    a.add_argument("--account")
    a.add_argument("--no-side-effects", action="store_true")
    a.add_argument("--json", action="store_true")
    a.add_argument("--verbose", action="store_true")
    a.add_argument("--no-color", action="store_true")

    args = p.parse_args(argv)

    if args.cmd == "list":
        print("servidor (%d)" % len(VERIFICACOES_SERVIDOR))
        for ident, spec, _, perigoso in VERIFICACOES_SERVIDOR:
            print("  %-32s %s%s" % (ident, spec, "  [chamada]" if perigoso else ""))
        print("cliente (%d)" % len(VERIFICACOES_CLIENTE))
        for ident, spec, _, _ in VERIFICACOES_CLIENTE:
            print("  %-32s %s" % (ident, spec))
        return 0

    if args.cmd in ("server", "all"):
        ctx = Contexto(args.url, token=args.token, outra_conta=args.account, verboso=args.verbose)
        res_s = _corre(ctx, VERIFICACOES_SERVIDOR, args.no_side_effects)
        if not args.json:
            report.imprimir(res_s, "Servidor %s" % args.url, cores=not args.no_color)
    else:
        res_s = []

    if args.cmd in ("client", "all"):
        ctx = Contexto(None, token=None, trace=_trace(getattr(args, "trace", None)))
        res_c = _corre(ctx, VERIFICACOES_CLIENTE, False)
        if not args.json:
            report.imprimir(res_c, "Cliente (trace)", cores=not args.no_color)
    else:
        res_c = []

    if getattr(args, "json", False):
        return report.json_out(res_s, res_c)

    total = len(res_s) + len(res_c)
    passou = sum(1 for r in res_s + res_c if r["ok"])
    if not args.no_color:
        print()
    print("%d de %d" % (passou, total))
    return 0 if passou == total else 1


if __name__ == "__main__":
    sys.exit(main())

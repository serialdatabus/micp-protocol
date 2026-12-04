"""Relatório: tabela para humanos, JSON para CI."""

import json

VERDE = "\033[32m"
VERMELHO = "\033[31m"
CINZA = "\033[90m"
FIM = "\033[0m"


def imprimir(resultados, titulo, cores=True):
    if cores:
        v, x, c, f = VERDE, VERMELHO, CINZA, FIM
    else:
        v = x = c = f = ""
    print()
    print("%s%s%s" % (c, titulo, f))
    largura = max(len(r["id"]) for r in resultados) if resultados else 20
    for r in resultados:
        marca = (v + "✓" + f) if r["ok"] else (x + "✗" + f)
        print("  %s %-*s  %s" % (marca, largura, r["id"], r["detalhe"]))
    ok = sum(1 for r in resultados if r["ok"])
    total = len(resultados)
    cor = v if ok == total else x
    print("  %s%d de %d%s" % (cor, ok, total, f))


def json_out(servidor, cliente):
    dados = {"micp": "0.3", "servidor": servidor, "cliente": cliente}
    total = len(servidor) + len(cliente)
    passou = sum(1 for r in servidor + cliente if r["ok"])
    dados["resumo"] = {"total": total, "passou": passou, "falhou": total - passou}
    print(json.dumps(dados, indent=2, ensure_ascii=False))
    return 0 if passou == total else 1

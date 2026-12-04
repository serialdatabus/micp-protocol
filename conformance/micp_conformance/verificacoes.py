"""As verificações do servidor. Cada uma devolve (ok, detalhe).

Cada verificação aponta para a secção da especificação que a exige.
Se uma verificação não tem secção, é porque a spec não diz nada: nesse caso
ou a spec ganha a frase, ou a verificação sai.
"""

import re

NOME_VALIDO = re.compile(r"^[a-z][a-z0-9_]*$")


def _erro_codigo(r):
    j = r.json
    if not isinstance(j, dict):
        return None
    e = j.get("error")
    if isinstance(e, dict):
        return e.get("code") or e.get("codigo")
    if isinstance(e, str):
        return e.split(":")[0].strip() or None
    return None


def check_discovery_requires_auth(ctx):
    r = ctx.get("/v1/discovery/integrations", token=None)
    if r.status not in (401, 403):
        return False, "sem token devolveu %s, esperado 401" % r.status
    return True, "401 sem token"


def check_discovery_shape(ctx):
    r = ctx.get("/v1/discovery/integrations")
    j = r.json
    if r.status != 200 or not isinstance(j, dict):
        return False, "status %s ou corpo não é objeto" % r.status
    if j.get("micp") != "0.3":
        return False, "campo micp é %r, esperado \"0.3\"" % j.get("micp")
    ints = j.get("integrations")
    if not isinstance(ints, list):
        return False, "campo integrations ausente ou não é lista"
    for i in ints:
        if not isinstance(i, dict) or "integration" not in i:
            return False, "entrada de integração sem campo integration"
        if not NOME_VALIDO.match(str(i["integration"])):
            return False, "nome de integração fora do alfabeto: %r" % i["integration"]
        if not isinstance(i.get("accounts"), list):
            return False, "integração %s sem lista accounts" % i["integration"]
    return True, "%d integrações" % len(ints)


def check_accounts_have_counts(ctx):
    r = ctx.get("/v1/discovery/integrations")
    j = r.json or {}
    for i in j.get("integrations", []) or []:
        for a in i.get("accounts", []) or []:
            if "methods" not in a:
                return False, "conta %s sem campo methods" % a.get("account")
            if not isinstance(a["methods"], int):
                return False, "methods de %s é %r, esperado número" % (a.get("account"), a["methods"])
    return True, "contagens presentes"


def check_no_internals(ctx):
    """A spec: o catálogo nunca publica para onde o servidor fala."""
    proibidos = ("endpoint", "request", "transport", "path", "destination", "destinations")
    alvos = ["/v1/discovery/integrations"]
    r1 = ctx.get("/v1/discovery/integrations")
    j1 = r1.json or {}
    nomes = [i.get("integration") for i in (j1.get("integrations") or []) if i.get("integration")]
    if nomes:
        alvos.append("/v1/discovery/integrations/" + nomes[0])
    for caminho in alvos:
        r = ctx.get(caminho)
        texto = (r.texto or "").lower()
        for p in proibidos:
            if '"%s"' % p in texto:
                return False, "%s expõe o campo %s" % (caminho, p)
    return True, "nenhum campo interno exposto"


def check_level2_shape(ctx):
    r1 = ctx.get("/v1/discovery/integrations")
    j1 = r1.json or {}
    nomes = [i.get("integration") for i in (j1.get("integrations") or []) if i.get("integration")]
    if not nomes:
        return True, "sem integrações para verificar (saltado)"
    r = ctx.get("/v1/discovery/integrations/" + nomes[0])
    j = r.json
    if r.status != 200 or not isinstance(j, dict):
        return False, "status %s no segundo nível" % r.status
    if j.get("micp") != "0.3":
        return False, "campo micp em falta no segundo nível"
    if j.get("integration") != nomes[0]:
        return False, "campo integration não bate com o pedido"
    for a in j.get("accounts", []) or []:
        for m in a.get("methods", []) or []:
            if "name" not in m or "description" not in m:
                return False, "método sem name ou description"
            if not isinstance(m.get("input", {}), dict):
                return False, "método %s sem objeto input" % m.get("name")
            if not isinstance(m.get("output", {}), dict):
                return False, "método %s sem objeto output" % m.get("name")
    return True, "segundo nível conforme"


def check_method_name_format(ctx):
    r1 = ctx.get("/v1/discovery/integrations")
    j1 = r1.json or {}
    nomes = [i.get("integration") for i in (j1.get("integrations") or []) if i.get("integration")]
    if not nomes:
        return True, "sem integrações (saltado)"
    r = ctx.get("/v1/discovery/integrations/" + nomes[0])
    j = r.json or {}
    for a in j.get("accounts", []) or []:
        for m in a.get("methods", []) or []:
            nome = str(m.get("name", ""))
            partes = nome.split(".")
            if len(partes) != 3:
                return False, "nome de método %r não tem três partes" % nome
            for p in partes:
                if not NOME_VALIDO.match(p):
                    return False, "parte %r de %r fora do alfabeto" % (p, nome)
    return True, "nomes com três partes em minúsculas"


def check_unknown_method(ctx):
    alvo = ctx.metodo_qualquer()
    if not alvo:
        return True, "sem métodos (saltado)"
    integ, conta, _ = alvo.split(".")
    corpo = {"input": {}}
    r = ctx.post("/v1/call/%s.%s.nao_existe" % (integ, conta), corpo)
    codigo = _erro_codigo(r)
    if r.status == 200:
        return False, "método inexistente devolveu 200"
    if codigo not in ("unknown_method", "metodo_desconhecido", "not_found", "unauthorized"):
        return False, "código %r, esperado unknown_method" % codigo
    return True, "recusado com %s" % codigo


def check_invalid_input(ctx):
    alvo, campos = ctx.metodo_com_campo_obrigatorio()
    if not alvo:
        return True, "sem método com campo obrigatório (saltado)"
    r = ctx.post("/v1/call/" + alvo, {"input": {}})
    codigo = _erro_codigo(r)
    if r.status == 200:
        return False, "input vazio devolveu 200"
    if codigo not in ("invalid_input", "entrada_invalida"):
        return False, "código %r, esperado invalid_input" % codigo
    # o servidor pode nomear qualquer campo obrigatório em falta, não só o primeiro
    if campos and not any(c in (r.texto or "") for c in campos):
        return False, "a resposta não nomeia nenhum campo em falta (%s)" % ", ".join(campos)
    return True, "invalid_input nomeia o campo (%s)" % ", ".join(campos)


def check_bad_token(ctx):
    r = ctx.get("/v1/discovery/integrations", token="micp_invalido_000000000000")
    if r.status not in (401, 403):
        return False, "token inválido devolveu %s" % r.status
    return True, "401 com token inválido"


def check_error_shape(ctx):
    r = ctx.post("/v1/call/nao.existe.metodo", {"input": {}})
    j = r.json
    if r.status == 200:
        return False, "chamada inválida devolveu 200"
    if not isinstance(j, dict):
        return False, "erro não é JSON"
    if j.get("ok") is False and isinstance(j.get("error"), dict):
        return True, "forma {ok:false, error:{...}}"
    if isinstance(j.get("error"), str) or "codigo" in j:
        return True, "erro com código (forma simples)"
    return False, "erro sem código legível: %s" % (r.texto or "")[:80]


def check_no_secret_names(ctx):
    """Nenhuma resposta deve trazer valores de segredos; nomes de campos, sim."""
    r = ctx.get("/v1/discovery/integrations")
    nomes = [i.get("integration") for i in (r.json or {}).get("integrations", []) if i.get("integration")]
    if not nomes:
        return True, "sem integrações (saltado)"
    r2 = ctx.get("/v1/discovery/integrations/" + nomes[0])
    texto = (r2.texto or "").lower()
    for marca in ('"password"', '"senha"', '"secret"', '"api_key"', '"token"'):
        if marca in texto and '"secrets"' not in texto:
            return False, "o catálogo traz o campo %s" % marca
    return True, "nenhum valor nem nome de segredo no catálogo"


def check_account_isolation(ctx):
    alvo = ctx.metodo_qualquer()
    if not alvo:
        return True, "sem métodos (saltado)"
    integ, conta, metodo = alvo.split(".")
    if not ctx.outra_conta:
        return True, "só há uma conta (saltado)"
    r = ctx.post("/v1/call/%s.%s.%s" % (integ, ctx.outra_conta, metodo), {"input": {}})
    if r.status == 200:
        return False, "o token de %s chamou a conta %s" % (conta, ctx.outra_conta)
    return True, "conta alheia recusada (%s)" % r.status


def check_content_type(ctx):
    r = ctx.get("/v1/discovery/integrations")
    ct = (r.headers.get("content-type") or "").lower()
    if "json" not in ct:
        return False, "content-type é %r" % ct
    return True, ct.split(";")[0]


def check_stable(ctx):
    a = ctx.get("/v1/discovery/integrations").json or {}
    b = ctx.get("/v1/discovery/integrations").json or {}
    na = sorted(i.get("integration") for i in (a.get("integrations") or []))
    nb = sorted(i.get("integration") for i in (b.get("integrations") or []))
    if na != nb:
        return False, "duas chamadas seguidas deram catálogos diferentes"
    return True, "%d integrações estáveis" % len(na)


def check_unknown_integration(ctx):
    r = ctx.get("/v1/discovery/integrations/nao_existe_xyz")
    if r.status == 200:
        j = r.json or {}
        if j.get("accounts"):
            return False, "integração inexistente devolveu contas"
        return True, "200 vazio"
    return True, "recusado com %s" % r.status


VERIFICACOES_SERVIDOR = [
    ("server-01-auth-required", "4 Calls: Authorization", check_discovery_requires_auth, False),
    ("server-02-discovery-shape", "5.1 Two discovery endpoints", check_discovery_shape, False),
    ("server-03-account-counts", "5.1 Two discovery endpoints", check_accounts_have_counts, False),
    ("server-04-no-internals", "5.1 What the catalogue never publishes", check_no_internals, False),
    ("server-05-level2-shape", "5.1 Two discovery endpoints", check_level2_shape, False),
    ("server-06-method-name-format", "4.1 The shape of a name", check_method_name_format, False),
    ("server-07-content-type", "5.1 Two discovery endpoints", check_content_type, False),
    ("server-08-stable-catalogue", "5.1 Two discovery endpoints", check_stable, False),
    ("server-09-unknown-integration", "5.2 When the answer is empty", check_unknown_integration, False),
    ("server-10-bad-token", "4 Calls: Authorization", check_bad_token, False),
    ("server-11-error-shape", "4.3 Error codes", check_error_shape, True),
    ("server-12-unknown-method", "4.3 Error codes", check_unknown_method, True),
    ("server-13-invalid-input", "4.3 Error codes", check_invalid_input, True),
    ("server-14-account-isolation", "4 Calls: one credential, one account", check_account_isolation, True),
    ("server-15-no-secret-names", "3 Keys", check_no_secret_names, False),
]


def _cliente_trace(ctx):
    return getattr(ctx, "trace", None)


def check_client_discovery_before_call(ctx):
    """O cliente tem de perguntar antes de chamar."""
    t = _cliente_trace(ctx)
    if not t:
        return True, "sem trace (saltado)"
    primeiro_call = next((i for i, e in enumerate(t) if "/v1/call/" in e.get("path", "")), None)
    if primeiro_call is None:
        return True, "o trace não tem chamadas"
    houve_descoberta = any("/v1/discovery/" in e.get("path", "") for e in t[:primeiro_call])
    if not houve_descoberta:
        return False, "chamou sem descobrir antes"
    return True, "descoberta antes da primeira chamada"


def check_client_envelope(ctx):
    t = _cliente_trace(ctx)
    if not t:
        return True, "sem trace (saltado)"
    for e in t:
        if "/v1/call/" in e.get("path", ""):
            corpo = e.get("body") or {}
            if set(corpo.keys()) - {"input"}:
                return False, "o corpo da chamada tem campos além de input: %s" % list(corpo)
            if "input" not in corpo:
                return False, "o corpo da chamada não tem input"
    return True, "corpo só com input"


def check_client_token_in_header(ctx):
    t = _cliente_trace(ctx)
    if not t:
        return True, "sem trace (saltado)"
    for e in t:
        corpo = (e.get("body_text") or "").lower()
        if "micp_" in corpo:
            return False, "o token aparece no corpo do pedido"
        if "token" in (e.get("path") or "").lower() and "discovery" not in (e.get("path") or ""):
            return False, "o token aparece no caminho"
    return True, "token só no cabeçalho"


def check_client_no_invented_method(ctx):
    t = _cliente_trace(ctx)
    if not t:
        return True, "sem trace (saltado)"
    vistos = set()
    for e in t:
        p = e.get("path", "")
        if "/v1/discovery/integrations/" in p:
            for m in (e.get("resposta_methods") or []):
                vistos.add(m)
    for e in t:
        p = e.get("path", "")
        if "/v1/call/" in p:
            nome = p.split("/v1/call/")[-1].split("?")[0]
            if vistos and nome not in vistos:
                return False, "chamou %s sem o ter visto na descoberta" % nome
    return True, "só chamou métodos anunciados"


def check_client_retry_only_5xx(ctx):
    t = _cliente_trace(ctx)
    if not t:
        return True, "sem trace (saltado)"
    for e in t:
        if e.get("retry") and e.get("status") and 400 <= int(e["status"]) < 500 and int(e["status"]) not in (408, 429):
            return False, "repetiu um pedido com status %s" % e["status"]
    return True, "não repetiu 4xx"


def check_client_error_surfaced(ctx):
    t = _cliente_trace(ctx)
    if not t:
        return True, "sem trace (saltado)"
    for e in t:
        if e.get("status") and int(e["status"]) >= 400 and not e.get("erro_mostrado"):
            return False, "o erro %s não foi mostrado ao modelo" % e["status"]
    return True, "erros mostrados"


VERIFICACOES_CLIENTE = [
    ("client-01-discovery-before-call", "6.2 From the model's reply to the request", check_client_discovery_before_call, False),
    ("client-02-call-envelope", "6.2 From the model's reply to the request", check_client_envelope, False),
    ("client-03-token-in-header", "4 Calls: Authorization", check_client_token_in_header, False),
    ("client-04-no-invented-method", "6.2 From the model's reply to the request", check_client_no_invented_method, False),
    ("client-05-retry-only-5xx", "6.3 When to try again", check_client_retry_only_5xx, False),
    ("client-06-error-surfaced", "4.3 Error codes", check_client_error_surfaced, False),
]

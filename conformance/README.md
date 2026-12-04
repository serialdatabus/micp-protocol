# Conformance — MICP 0.3

A specification is a claim. This is the instrument that measures it.

Two things can be checked: a **server** (does it behave as the specification requires) and a
**client** (does it use the server the way the specification requires).

## Running it

Nothing to install. The package has no dependencies and uses only the standard library.

```bash
# Against a server, with a token
python3 -m micp_conformance server --url https://server.example --token micp_...

# Only the checks that cannot cause a side effect (safe against someone else's server)
python3 -m micp_conformance server --url https://server.example --token micp_... --no-side-effects

# A client, from a recorded trace
python3 -m micp_conformance client --trace trace.jsonl

# What exists
python3 -m micp_conformance list

# For CI
python3 -m micp_conformance server --url ... --token ... --json
```

Or, with a package manager:

```bash
pipx install ./conformance     # or: uvx --from ./conformance micp-conformance
micp-conformance server --url ... --token ...
```

The exit code is `0` when everything passes and `1` otherwise, so it drops into any pipeline.

## What a server is checked for

| # | Check | Specification |
|---|---|---|
| 01 | Discovery refuses a request without a token | 4, Calls |
| 02 | Discovery answers with `micp: "0.3"` and a list of integrations | 5.1 |
| 03 | Each account carries a count of enabled methods | 5.1 |
| 04 | The catalogue never publishes endpoint, request, transport or path | 5.1 |
| 05 | The second level carries name, description, input and output | 5.1 |
| 06 | Every method name has three parts, in lowercase | 4.1 |
| 07 | Answers are `application/json` | 5.1 |
| 08 | Two consecutive catalogues are the same | 5.1 |
| 09 | An integration that does not exist is not invented | 5.2 |
| 10 | An invalid token is refused | 4 |
| 11 | Errors have a readable code | 4.3 |
| 12 | An unknown method is refused, not executed | 4.3 |
| 13 | A missing required input names the field | 4.3 |
| 14 | A token cannot call another account | 4 |
| 15 | The catalogue contains no secret values | 3 |

Four of these make a call and are skipped with `--no-side-effects` (11, 12, 13, 14). None of them
can reach a provider: they fail validation or authorization before anything leaves the server.

## What a client is checked for

The client check does not run a model. It reads a **trace**: one JSON object per line, one line
per HTTP request the client made.

```json
{"path": "/v1/discovery/integrations", "status": 200}
{"path": "/v1/discovery/integrations/gmail", "status": 200, "resposta_methods": ["gmail.elizeu.send"]}
{"path": "/v1/call/gmail.elizeu.send", "status": 200, "body": {"input": {"to": "a@b.pt"}}}
```

| # | Check | Specification |
|---|---|---|
| 01 | Discovery happens before the first call | 6.2 |
| 02 | The call body carries only `input` | 6.2 |
| 03 | The token travels in the header, never in the body or the path | 4 |
| 04 | The client only calls methods it has seen announced | 6.2 |
| 05 | It retries on 5xx, never on 4xx | 6.3 |
| 06 | A server error is shown to the model, not swallowed | 4.3 |

A client that records its trace honestly can prove its own conformance. A `trace.example.jsonl`
is included.

## Limits, said plainly

- This measures the **contract**, not security, performance or the quality of an integration.
- Passing does not mean the provider works; it means the server obeys the specification.
- The client checks depend on a truthful trace. They catch carelessness, not dishonesty.

## Adding a check

A check is a function that returns `(ok, detail)`, plus one line in the table at the bottom of
`micp_conformance/verificacoes.py`, with the specification section it enforces. If a check has no
section, either the specification gains the sentence or the check is not a conformance check.

## Testing the tester

```bash
cd conformance && python3 -m unittest discover -s tests -t .
```

The suite is run against a fake server in two modes: one conformant, and one with known defects.
The conformant one must pass everything; each defect must be caught by the right check.

# MICP: Managed Integration & Credential Protocol

**Version 0.3** · [micpprotocol.com](https://micpprotocol.com) · [Paper (PDF)](spec/MICP-v0.3.pdf)

A protocol for one server that holds connections to many services (Google, Microsoft, Stripe,
Telegram, a mailbox) and performs calls on their behalf, so that an agent never holds a credential.

An agent asks what it can call, calls it by name, and receives a structured answer. It never sees a
token, a host, an endpoint or a schema it was not meant to see. The server keeps the credential,
decides what the caller may reach, and records every call.

```
caller ──► integration server ──► provider
           vault · accounts · methods
           the key stays here
```

## The model

Three nouns, and one rule for each:

- An **integration** is a type: `gmail`, `stripe`, `telegram`. It declares its methods and what an
  account for it needs.
- An **account** is one credential attached to an integration. Accounts are data: adding the tenth
  mailbox is one row, not a new integration.
- A **method** is one operation with a contract: an input schema, an optional output schema, a
  transport, and a request template. It contains no code.

A **pack** is the file that describes one integration. It is a type, not an instance: it carries the
*schema* of an account (which fields to fill, which values to keep secret) and never an account
itself.

```json
{
  "micp": "0.3",
  "integration": "gmail",
  "description": "Send and read mail through a Google account.",
  "guide": [ { "text": "Create an app password.", "url": "https://myaccount.google.com/apppasswords" } ],
  "account": {
    "fields":  { "email": { "type": "email", "required": true } },
    "secrets": { "app_password": { "required": true } }
  },
  "methods": {
    "send": {
      "transport": "smtp",
      "endpoint": { "host": "smtp.gmail.com", "port": 465, "tls": "implicit" },
      "request": {
        "auth":    { "user": "{{account.email}}", "password": "{{secrets.app_password}}" },
        "message": { "to": "{{input.to}}", "subject": "{{input.subject}}", "body": "{{input.body}}" }
      },
      "fields": { "to": { "type": "email", "required": true } }
    }
  },
  "destinations": ["smtp.gmail.com"]
}
```

## The endpoints

Three in total: two to ask, one to call.

```http
GET  /v1/discovery/integrations                → the integrations this credential can reach
GET  /v1/discovery/integrations/{name}         → the methods of one integration, with schemas
POST /v1/call/{integration}.{account}.{method} → { "ok": true, "output": { … } }
```

The catalogue publishes names, descriptions and schemas. It never publishes a `path`, a transport,
an endpoint, a host or a secret: those live in the pack's request template and stay on the server.

## Where the specification lives

The canonical text is the paper and the reference page, not this file:

| What | Where |
|---|---|
| The documentation, 0.3, 50 pages | [`spec/MICP-v0.3.pdf`](spec/MICP-v0.3.pdf) · [micpprotocol.com](https://micpprotocol.com) |
| The pack format, field by field | [micpprotocol.com/pack-format](https://micpprotocol.com/pack-format) |
| The discovery endpoints | [`spec/MICP-discovery.pdf`](spec/MICP-discovery.pdf) |
| A pack from start to finish | Appendix A of the paper |
| Connecting an agent | [micpprotocol.com/agent.html](https://micpprotocol.com/agent.html) |
| Hermes plugin, two tools | [serialdatabus/hermes-plugin-micp](https://github.com/serialdatabus/hermes-plugin-micp) |

## Status

Version 0.3 is the current specification. The reference implementation (the integration server of a
private platform) still speaks 0.2 in three places, and says so rather than pretending otherwise:

| Element | State |
|---|---|
| Declarative methods over `http`, `smtp`, `imap` | implemented |
| Accounts as data, methods enabled per account | implemented |
| Audit of calls, vault with AES-256-GCM and rotation | implemented |
| Account schema in packs | specified, not built |
| Two-level discovery | specified, not built |
| Credential scope and per-method grants | specified, not built |
| Idempotency per request | specified, not built |

## What 0.3 changed

- A pack became a type: the account schema replaced the accounts inside it.
- The guide moved to the top level, written for a person and never sent to an agent.
- Requests took a fixed shape per transport: `headers · query · body` for http, `auth · message`
  for smtp, `auth · mailbox · fetch` for imap.
- The answer format is declared: `json`, `text` or `none`.
- Discovery split into two endpoints and is bounded by the credential.
- Removed: accounts in packs, default methods, and the connection test.

## Conformance, in short

An implementation conforms if, among other things: a pack carries the schema of an account and never
an account; secrets are referenced with `{{secrets.name}}` and never embedded; every integration
declares an allowlist of destinations; discovery returns only the accounts the credential can reach;
a caller can only call what was announced; calls are idempotent per request; errors are typed; the
vault key lives outside the database; and every call is recorded.

The full list is in §7 of the paper.

### Checking it instead of claiming it

Claims are cheap. This repository ships the instrument:

```bash
python3 -m micp_conformance server --url https://your-server --token micp_...   # 15 checks
python3 -m micp_conformance client --trace trace.jsonl                          # 6 checks
python3 -m micp_conformance list
```

No dependencies, standard library only, exit code 0 or 1. Four of the server checks make a call and
are skipped with `--no-side-effects`, which is the mode to use against someone else's server. Client
checks read a trace of the requests the client made, so they never need a model.

The table of checks, what each one enforces and which section requires it, is in
[`conformance/README.md`](conformance/README.md). A check without a section is either a missing
sentence in the specification or not a conformance check.

The suite is itself tested: a fake server in two modes, one conformant and one with known defects.
The conformant one must pass everything, and each defect must be caught by the right check.

## Author

Elizeu Carlos, senior software engineer.
[LinkedIn](https://www.linkedin.com/in/elizeu-carlos-618941121) · [elizeucarlos.dev](https://elizeucarlos.dev) · elizeucarlos@gmail.com

## How to cite

> Carlos, E. (2026). *MICP: Managed Integration & Credential Protocol* (Version 0.3) [White paper].
> Zenodo. https://doi.org/10.5281/zenodo.XXXXXXX

## License and terms of use

Copyright © 2026 Elizeu Carlos. All rights reserved.

This specification may be read and quoted (up to 150 words) for review, commentary or academic
citation, with attribution and a link to [micpprotocol.com](https://micpprotocol.com). It may not be
reproduced, redistributed, modified, translated or republished, in whole or in part, without prior
written permission. Independent implementations of the protocol require a separate licence.

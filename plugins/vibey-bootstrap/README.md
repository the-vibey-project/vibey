# Azure Bootstrap

Helps you use `vibey-bootstrap`, a Python library for Azure Functions and container apps. At startup, logging needs configuration and loading configuration needs logging. The library breaks that circle.

**Use it when** you are calling the library from Python, or calling such a backend from Next.js. It is a usage reference.

```text
/plugin install vibey-bootstrap@vibey
```

## Get the library

The library ships inside the `vibey-engine` package on PyPI (MIT, Python ≥ 3.12). It is pure Python, and there is no separate `vibey-bootstrap` project on PyPI.

```bash
pip install vibey-engine
```

You import it as `vibey_bootstrap`, and its command is `vibey-bootstrap`. This plugin describes library v4.0.0.

It was formerly the `azure-bootstrap` plugin. The library was renamed **vibey-bootstrap** in 4.0.0.

On top of startup, the library adds shared services that work with any web framework:

- logging, correlation IDs, tracing, counters and tiered alerts
- input hardening, webhook sign-in checks and Service Bus handling
- AI usage tracking, health probes and ten log transports (destinations)
- database outbox, ACS email, hardened HTTP, AKS runtime and governance
- a `vibey-bootstrap` command that generates starter code (scaffold)

## Skills

- **vibey-bootstrap-core**: installation, the optional extras (v2 and v3), and the v1 bootstrap in 4 phases.
  - Startup: `initialize_application`, which setting wins, and the local-override rule.
  - API: the configuration and secrets repositories, interfaces and exceptions.
  - Also: v1 environment variables and the `vibey-bootstrap` command.
- **vibey-bootstrap-primitives**: the v2 Tier 1 tools that are always on, using only the standard library. It covers all ten transports: console, App Insights, Sumo Logic, Panther, file, blob, sql, nosql, ADX and Event Hubs.
- **vibey-bootstrap-subpackages**: parts you opt into.
  - Tier 2 and Tier 3 subpackages.
  - v3 runtime modules: db/outbox, email, http, documentdb, aks, governance and scaffold templates.
  - v3 extensions: HMAC verification, async Service Bus, audit chain and tenant credentials.
  - Four end-to-end recipes.
- **vibey-bootstrap-typescript**: TypeScript and Next.js.
  - Calling the Python backend: API-key endpoints, a Graph-style webhook, health probes and `/api/metrics`.
  - Rewriting the portable tools in TypeScript, including HMAC action tokens that work byte for byte with Python's.
  - Appendices on environment variables, testing and troubleshooting.

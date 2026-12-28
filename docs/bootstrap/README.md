---
description: "Reference for vibey-bootstrap, the cross-cutting layer for Azure Functions, FastAPI services and AKS workers inside vibey-engine: install, the four-phase bootstrap, extras, examples and gates."
---

# vibey-bootstrap: bootstrap logging, configuration and telemetry in one call

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** vibey-bootstrap is a Python library for Azure Functions,
> FastAPI services and AKS workers. One call, `initialize_application()`, does three things:
>
> - sets up logging;
> - loads Azure App Configuration and Key Vault values into `os.environ`;
> - starts Application Insights.
>
> It ships inside `vibey-engine`. Install `vibey-engine[azure]` for the Azure core, or
> `vibey-engine[bootstrap-all]` for every optional feature. Import it from
> `vibey.infrastructure.bootstrap`.

Everything past that one call is opt-in: alerts, tracing, Service Bus, ten log transports and a
scaffold CLI. vibey's own hub is built on the library.

[![Ships in vibey](https://img.shields.io/pypi/v/vibey-engine?label=ships%20in%20vibey)](https://pypi.org/project/vibey-engine/)
[![Python](https://img.shields.io/pypi/pyversions/vibey-engine.svg)](https://pypi.org/project/vibey-engine/)
[![CI/CD](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)

## Where it lives now

`vibey-bootstrap` is part of the [the-vibey-project/vibey](https://github.com/the-vibey-project/vibey)
monorepo, at [`src/vibey/infrastructure/bootstrap`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/bootstrap)
(vibey ADR-0021).

It is no longer published on its own. It ships inside the
[`vibey-engine`](https://pypi.org/project/vibey-engine/) package, so `pip install vibey-engine`
installs it (vibey ADR-0037).

It was formerly called **azure-bootstrap**. [NOTICE.md](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/notice.md) records
where it came from.

## Why it exists: logging and configuration wait on each other

Every Azure app meets the same deadlock at startup. You need logging to report that
configuration is loading, but App Insights logging needs configuration before it can start.

Most repositories solve this with a copied `src/infrastructure/` folder, and the copies drift
apart. This library is that folder, done once, tested and versioned.

The **four-phase bootstrap** breaks the cycle:

1. **Console logging.** It works immediately, before anything loads.
2. **Telemetry from the environment.** App Insights starts if
   `APPLICATIONINSIGHTS_CONNECTION_STRING` is already set.
3. **Configuration.** Azure App Configuration and Key Vault references are loaded into
   `os.environ`. Your local values (`local.settings.json`, your shell) always win, because
   nothing is overwritten.
4. **Telemetry upgrade.** If the connection string only arrived with the configuration, App
   Insights starts now.

Three rules hold for the optional parts:

- Every extra is opt-in, and most need only the Python standard library.
- Log transports never block, never raise, and use a bounded buffer.
- `USE_MOCK_BOOTSTRAP=true` runs everything without Azure.

## Quick start

You need Python 3.12+.

```bash
pip install 'vibey-engine[azure]'
```

That installs the library with its App Config, Key Vault and App Insights core. A plain
`pip install vibey-engine` also carries the library, without the Azure SDKs.

```python
import os
from vibey.infrastructure.bootstrap.services.application_bootstrap import (
    ApplicationBootstrap,
)
from vibey.infrastructure.bootstrap.services.bootstrap_logging import (
    BootstrapLogging,
)

# Usable before the bootstrap completes
logger = BootstrapLogging.get_bootstrap_logger(__name__)

# Runs all four phases
config_repo = ApplicationBootstrap.initialize_application()

# App Config + Key Vault values are in os.environ
db_host = os.getenv("DATABASE_HOST")
```

The same code runs locally and in Azure. When App Configuration is not configured, the library
falls back to plain environment variables.

There is no `vibey_bootstrap` import package. Each helper is a static method on a class in
`vibey.infrastructure.bootstrap`, with one class per module.

## Worked example: production-grade logging in four calls

```python
from vibey.infrastructure.bootstrap.services._strict_logger import (
    _StrictLogger,
)
from vibey.infrastructure.bootstrap.services.bootstrap_bootstrap import (
    BootstrapBootstrap,
)
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher


def my_email_sender(recipients, subject, html_body):
    ...  # any callable with this signature (Graph, SendGrid, ACS)


_StrictLogger.configure_logging()
Dispatcher.install_global_exception_hooks()
BootstrapBootstrap.ensure_bootstrap()
Dispatcher.register_dispatcher(
    my_email_sender, recipients=["dev-alerts@example.com"]
)
```

After this:

- every line sent through the standard `logging` module carries a correlation ID, which ties
  together the lines of one request;
- extra fields print as `key=repr(value)` pairs you can grep;
- noisy third-party loggers are silenced;
- uncaught exceptions send CRITICAL alerts, with deduplication, rate-limiting and escalation.

[examples/01_quickstart.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/01_quickstart.py) is a version you can run.

## Installing the extras

`vibey-engine` offers the library's optional features through two extras, declared in the root
`pyproject.toml`.

| Install | What it adds |
|---|---|
| `pip install vibey-engine` | The library itself and the `vibey-bootstrap` command |
| `pip install 'vibey-engine[azure]'` | What the four-phase bootstrap needs in Azure |
| `pip install 'vibey-engine[bootstrap-all]'` | Everything any optional feature needs |

**`azure`** installs the App Configuration, Key Vault, Azure Identity and Azure Monitor
OpenTelemetry SDKs.

**`bootstrap-all`** installs the Azure set plus:

- **Web and HTTP:** FastAPI and requests.
- **Azure services:** Service Bus, Blob Storage, Communication Email, Cosmos, Kusto and Event
  Hubs.
- **Databases:** SQLAlchemy, Alembic and PyMongo.
- **Helpers:** APScheduler, tenacity and pypdf.

`vibey-engine` has no finer per-feature extras. The
[Usage Guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/USAGE.md#1-installation--extras) lists what each feature needs.

## What's in the box

The layers keep the version names they were released under. From `vibey-engine`,
`[bootstrap-all]` covers every one of them.

**v1 core** (needs `azure`)

- The four-phase bootstrap, `EnhancedConfigRepository` and `TelemetryManager`.

**v2 Tier 1** (always on, standard library only, needs no extra)

- Structured logging, correlation IDs, masking, `@traced` and counters.
- An error vocabulary, soft-fail and phases.
- Validation, path safety and fail-close environment helpers.

**v2 Tier 2/3** (opt-in, needs `bootstrap-all` for third-party packages)

- Tiered alerts, health probes, heartbeat and FastAPI middleware.
- A Service Bus consumer with its dead-letter queue (DLQ).
- Webhook auth, ingress hardening and HMAC tokens.
- An AI usage tracker.

**v3** (opt-in, needs `bootstrap-all` for third-party packages)

- Ten log transports.
- SQLAlchemy with an outbox, ACS email, a hardened HTTP client and a DocumentDB factory.
- AKS runtime helpers, governance and the `vibey-bootstrap` scaffold CLI.

<details>
<summary>Feature inventory by release</summary>

**v2: logging, tracing and alerts**

- Structured logging: `ExtraFieldsFormatter`, `correlation_scope`, masking of secrets, emails and
  control characters, and noisy-logger silencing.
- `@traced`, with latency histograms and slow-budget alerts.
- `alert_dev_team` with WARN / ERROR / CRITICAL, deduplication, rate-limiting and escalation.
- `install_global_exception_hooks`.

**v2: errors and partial failure**

- `PipelineError`, with `UnrecoverableError` and `TransientError` below it, and
  `is_unrecoverable`.
- Soft-fail and per-phase guards.

**v2: untrusted input**

- A 4-gate attachment classifier: extension → MIME → size → magic bytes.
- Zip-bomb defense and PDF action stripping.
- A filename sanitizer and root confinement.

**v2: Service Bus and webhooks**

- Service Bus `handle_message`, which decides between dead-letter and abandon, and
  `lock_for_process`.
- `install_graph_webhook_route`, with validation handshake, clientState verification,
  deduplication and rate limit.
- A DLQ digest with HMAC-signed resubmit tokens.

**v2: operations**

- An AI usage tracker: tokens and cost, sliding windows and a soft TPM cap.
- Health probes, FastAPI middleware, and a heartbeat with a consumer watchdog.
- Dynamic log-level refresh and the `/api/metrics` aggregator.

**v3**

- Ten logging transports: console, App Insights, Sumo Logic, Panther, file, blob, SQL, NoSQL, ADX
  and Event Hubs. All share the `_BufferedShipper` guarantees.
- A SQLAlchemy session factory, Alembic helpers and a transactional outbox.
- `AcsEmailSender`.
- A hardened synchronous `requests` session and an optional async `httpx` client.
- A Mongo/Cosmos client factory configured from the environment.
- AKS `build_info`, SIGTERM handlers and a leader-election stub.
- A budget guard and usage tracking hooks.
- `vibey-bootstrap list|scaffold` for Terraform/Bicep/Helm/GitOps/CI/policy templates.

The [CHANGELOG](https://github.com/the-vibey-project/vibey/blob/develop/docs/history/bootstrap-changelog.md) catalogs every entry by tier.

</details>

### What the v1 to v4 labels mean

The labels name the history of the API. They are not today's version number, because the library
now takes the version of `vibey-engine`.

The old v2, v3 and v4 lines kept the v1 API surface. v4 changed only the distribution and import
name; [MIGRATING-TO-V4.md](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/migrating/to-v4.md) covers that rename. The later
move into `vibey-engine` changed the import paths again, to the ones on this page.

## The `vibey-bootstrap` command

| Command | What it does |
|---|---|
| `vibey-bootstrap version` | Print the package version |
| `vibey-bootstrap list` | List the templates |
| `vibey-bootstrap scaffold NAME [--out DIR] [--var k=v]` | Copy one template |
| `azbootstrap …` | Deprecated alias for `vibey-bootstrap` |

- **`list`** shows the Bicep, CI, GitOps, Helm, policy and Terraform templates.
- **`scaffold`** copies a template, for example `helm/worker/Chart.yaml.template`, to `--out`
  (the current folder by default) and substitutes each `--var`.
- **`azbootstrap`** dates from before the 4.0.0 rename. It prints a one-line warning, then runs
  `vibey-bootstrap`.

## How vibey itself uses it

vibey uses its own family's libraries wherever they already do the job. That is the dogfood rule
(ADR-0017), so the hub (`src/vibey/infrastructure/engine/controllers/`) takes these parts from here:

| Module | What the hub uses it for |
|---|---|
| `fastapi_middleware` | Timing each request |
| `metrics` | The metrics snapshot at `/api/metrics` |
| `token_bucket` | A rate limit for each principal |
| `security` | Comparing secrets in constant time |
| `hmac` | Checking a paired device's HMAC signature |

vibey's `domain/` layer may not import the library, because it carries the Azure SDK and
OpenTelemetry. `import-linter` enforces that.

## Examples

[examples/](https://github.com/the-vibey-project/vibey/tree/develop/examples/bootstrap/)
holds 42 numbered files, each showing one concept (01 to 39, then 44 to 46), and 3 end-to-end app
templates.

Files 01 to 38 set `USE_MOCK_BOOTSTRAP=true` themselves, so they need no Azure account. Each ends
with an `# ── Expected output ──` block to compare against. Start with:

| File | Concept |
| --- | --- |
| [01_quickstart.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/01_quickstart.py) | 30-second setup |
| [03_correlation_scope.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/03_correlation_scope.py) | Correlation IDs across nested calls |
| [09_soft_fail.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/09_soft_fail.py) | Continuing with a degraded result |
| [21_consumer_wrapper.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/21_consumer_wrapper.py) | Service Bus handler |
| [39_v3_transports.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/39_v3_transports.py) | All ten log sinks |
| [e2e_azure_function.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/e2e_azure_function.py) | Full Azure Function |
| [e2e_fastapi_pipeline.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/e2e_fastapi_pipeline.py) | Full FastAPI app |
| [e2e_aks_sb_worker.py](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/e2e_aks_sb_worker.py) | Full AKS Service Bus consumer |

[examples/README.md](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/README.md) gives the reading order and what each
example needs.

## Docs & links

- **[Documentation](https://github.com/the-vibey-project/vibey/tree/develop/docs/bootstrap):** the usage guide and the migration guides.
- **[Usage Guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/USAGE.md):** the installation and extras matrix, every
  subpackage, three end-to-end recipes, and TypeScript/Next.js integration.
- **API Reference:** [`gen_pages.py`](https://github.com/the-vibey-project/vibey/blob/develop/scripts/bootstrap/gen_pages.py) renders it from
  docstrings and signatures when a docs site is built. The standalone Pages site that hosted it
  has been retired.
- **[CHANGELOG](https://github.com/the-vibey-project/vibey/blob/develop/docs/history/bootstrap-changelog.md)**
- **[PyPI (`vibey-engine`)](https://pypi.org/project/vibey-engine/)**
- **[Issues](https://github.com/the-vibey-project/vibey/issues)**
- **[Security policy](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)**

**Migration guides**

- **[v1 → v2](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/migrating/from-v1.md)**
- **[v2 → v3](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/migrating/to-v3.md)** (additive)
- **[v3 → v4](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/migrating/to-v4.md)** (distribution and import-name rename)

These guides are older than the move into `vibey-engine`. They suggest the pin
`vibey-bootstrap>=4,<5`, which names a distribution that is no longer released (ADR-0037). Depend
on `vibey-engine` instead.

## Related projects

These belong to the same open-source family. The first three entries are MIT-licensed and ship
inside the one [`vibey-engine`](https://pypi.org/project/vibey-engine/) package (vibey ADR-0037).

- **[claudeloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/claudeloop)** and
  **[codexloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/codexloop)** run coding sessions on their own. They share one
  contract and drive different vendors.
- **[vibey](https://github.com/the-vibey-project/vibey)** is the six-phase queue conductor over the
  loop runners.
- **[vibey-skills](https://github.com/the-vibey-project/vibey/tree/develop/plugins)** is the Claude Code plugin marketplace: 153 plugins / 826 Agent
  Skills, including a plugin for this library.
- **[clippy-pet](https://github.com/adammatthewsteinberger/clippy-pet)** is the fun one, in its own
  repository.

**Background reading**

- The [vibey research paper](https://the-vibey-project.github.io/vibey/main/paper/)
  ([PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf)).
- The vibey book ([PDF](https://the-vibey-project.github.io/vibey/main/book.pdf),
  [EPUB](https://the-vibey-project.github.io/vibey/main/book.epub),
  [print HTML](https://the-vibey-project.github.io/vibey/main/book-print.html)).

## Contributing

The library is part of the one `vibey-engine` project, so it uses the repository's setup, tests
and gates:

```bash
git clone https://github.com/the-vibey-project/vibey.git
cd vibey
uv run --extra dev vibey-gh setup
uv run pytest tests/infrastructure/bootstrap -q --no-cov
```

Branch from `develop` and use Conventional Commits.
[CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md) has the details.

## License & attribution

The license is MIT; see [LICENSE](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE).

The library was originally developed as TheViziusGroup/azure-bootstrap while at The Vizius Group.
It was republished with The Vizius Group's permission as adammatthewsteinberger/vibey-bootstrap, a
standalone repository that has since been folded into this monorepo.
[NOTICE.md](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/notice.md) has the full notice.

## Where next

- [The Usage Guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/bootstrap/USAGE.md):
  every subpackage and the full extras matrix.
- [examples/README.md](https://github.com/the-vibey-project/vibey/blob/develop/examples/bootstrap/README.md):
  the examples in reading order.
- [ADR-0017](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0017-dogfood-the-family-first.md):
  why vibey uses this library rather than writing its own.

## Say it in one line

vibey-bootstrap gets an Azure app's logging, configuration and telemetry running in one call.
vibey's own hub is built on its rate limiter, metrics and signature checks.

---

Built by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com) · [more open source](https://vibewithadam.matthewsteinberger.com/open-source)

# Migrating to vibey-bootstrap 4.0.0

4.0.0 was a **rename-only** major release. `azure-bootstrap` is now
**`vibey-bootstrap`**, published under
adammatthewsteinberger/vibey-bootstrap
(see [NOTICE.md](../notice.md) for the attribution history). No function, class,
signature, default, or environment variable changed in 4.0.0 — only the names you typed
to install and import it.

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** The library now ships inside `vibey-engine`, and there is no
> `vibey_bootstrap` import package. Install `vibey-engine` and import from
> `vibey.infrastructure.bootstrap`, where each former function is a static method on a class.

| | 3.x | 4.0.0 |
|---|---|---|
| PyPI distribution | `azure-bootstrap` | `vibey-bootstrap`, and from vibey 1.0.0 the `vibey-engine` package that carries it (vibey ADR-0037) |
| Import package | `azure_bootstrap` | `vibey_bootstrap` at 4.0.0; `vibey.infrastructure.bootstrap` inside `vibey-engine` |
| Console script | `azbootstrap` | `vibey-bootstrap` (`azbootstrap` kept as a deprecated alias) |
| GitHub | `TheViziusGroup/azure-bootstrap` | `adammatthewsteinberger/vibey-bootstrap` |
| Docs | `theviziusgroup.github.io/azure-bootstrap` | `the-vibey-project.github.io/vibey-bootstrap` |

## Upgrade steps

1. Swap the dependency:

   ```bash
   pip uninstall azure-bootstrap
   pip install vibey-engine        # carries the library (vibey ADR-0037)
   ```

   The per-feature extra names are gone; `vibey-engine` declares two aggregates,
   `pip install 'vibey-engine[azure]'` and `pip install 'vibey-engine[bootstrap-all]'`.

2. Change the imports. A find-and-replace is not enough, because functions moved onto classes:

   ```python
   # before: from azure_bootstrap import initialize_application, get_bootstrap_logger
   from vibey.infrastructure.bootstrap.services.application_bootstrap import ApplicationBootstrap
   from vibey.infrastructure.bootstrap.services.bootstrap_logging import BootstrapLogging

   logger = BootstrapLogging.get_bootstrap_logger(__name__)
   config_repo = ApplicationBootstrap.initialize_application()
   ```

   The [Usage Guide](../USAGE.md) shows the module and class for every helper.

3. Rename the CLI in scripts and CI:

   ```bash
   azbootstrap list        →  vibey-bootstrap list
   azbootstrap scaffold …  →  vibey-bootstrap scaffold …
   ```

   `azbootstrap` still works in 4.x — it prints a one-line deprecation notice to
   stderr and then delegates to `vibey-bootstrap`. It will be removed in a
   future major release.

4. Update any pins, `requirements.txt`, `pyproject.toml`, Dockerfiles, and
   Helm/Terraform templates that reference the old distribution name.

5. If you filter or route logs by logger name, note that logger names derived from the
   package now start with `vibey.infrastructure.bootstrap` (for example
   `vibey.infrastructure.bootstrap.services.retry.<op>`). Environment variables — including
   `AZURE_BOOTSTRAP_ALLOW_RESET` — are **unchanged**.

## What did **not** change

- All environment variables (`USE_MOCK_BOOTSTRAP`, `APPLICATIONINSIGHTS_CONNECTION_STRING`,
  `AZURE_APPCONFIG_*`, transport settings, …).
- Python support: `vibey-engine` needs 3.12+.

## Why a major bump for a rename?

Changing the import path is a breaking change for every consumer, so SemVer
requires a major. The old `azure-bootstrap` distribution on PyPI will not
receive further releases beyond a final pointer release; pin `vibey-bootstrap`
going forward.

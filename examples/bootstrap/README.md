# vibey-bootstrap examples (v2 + v3): one concept per file

Reading a library's reference is slow when you want one working pattern to copy. These files give
you the pattern.

Each numbered file shows one concept and runs on its own. No file shares helpers with another, so
you can copy one into your project as it is.

They are for anyone building Azure Functions, FastAPI services or AKS workers with
[vibey-bootstrap](../../docs/bootstrap/README.md). From the repository root:

```bash
pip install vibey-engine
python examples/bootstrap/01_quickstart.py
```

The library ships inside `vibey-engine` and takes its version. The v2 and v3 labels here name the
release that added a feature; v3 was `3.0.0`.
[MIGRATING-TO-V3.md](../../docs/bootstrap/migrating/to-v3.md) covers the v3-only features:
database and outbox, email, HTTP client, AKS runtime, scaffold CLI and ten logging transports.

## 30-second quick start

```python
from vibey.infrastructure.bootstrap.services._strict_logger import (
    _StrictLogger,
)
from vibey.infrastructure.bootstrap.services.bootstrap_bootstrap import (
    BootstrapBootstrap,
)
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher


def my_email_sender(recipients, subject, html_body):
    ...  # any callable matching this signature


_StrictLogger.configure_logging()
Dispatcher.install_global_exception_hooks()
BootstrapBootstrap.ensure_bootstrap()
Dispatcher.register_dispatcher(
    my_email_sender, recipients=["dev-alerts@example.com"]
)
```

[01_quickstart.py](01_quickstart.py) is a runnable version with a mock sender.

## Running the examples

Files 01 to 38 need no Azure account. They set both of these variables for themselves where they
need them; export them for your own copies:

```bash
# Skip the real Azure calls (mock mode)
export USE_MOCK_BOOTSTRAP=true

# Allow resets of shared state (counters, latency histograms)
export AZURE_BOOTSTRAP_ALLOW_RESET=1
```

Then run any example directly, from the repository root:

```bash
python examples/bootstrap/03_correlation_scope.py
```

Three files behave differently:

- **38** stops at once with an `UnboundLocalError`, because of a bug in the example file. Read it
  for the pattern, but do not expect it to run.
- **44** needs a database and Azure Communication Services (ACS).
- **45** makes a real request to `httpbin.org`.

## Reading order

The numbers run roughly from the most basic to the most specialized. Start at 01 and read until
the patterns stop being relevant to you.

### 01 to 07: logging, tracing and local setup

| File | Use this if you need to … |
| --- | --- |
| [01_quickstart.py](01_quickstart.py) | Set up a new project with production-grade defaults in 30 seconds |
| [02_structured_logging.py](02_structured_logging.py) | Print extras as greppable `key=repr` pairs; mask secrets at the call site |
| [03_correlation_scope.py](03_correlation_scope.py) | Carry correlation IDs across nested sync + async calls |
| [04_traced_decorator.py](04_traced_decorator.py) | Add latency + alert-on-error to any function with one decorator |
| [05_slow_thresholds.py](05_slow_thresholds.py) | Get a WARN alert when an operation breaches its time budget |
| [06_counters.py](06_counters.py) | Track best-effort observability counts across threads |
| [07_local_settings.py](07_local_settings.py) | Use `local.settings.json` for dev without overriding existing env |

### 08 to 14: errors, validation and retries

| File | Use this if you need to … |
| --- | --- |
| [08_exception_hierarchy.py](08_exception_hierarchy.py) | Sort pipeline errors into dead-letter or retry |
| [09_soft_fail.py](09_soft_fail.py) | Continue with a degraded result when an optional feature breaks |
| [10_phases.py](10_phases.py) | Run a multi-stage pipeline where one stage's bug must not stop the rest |
| [11_validation.py](11_validation.py) | Reject poison queue payloads before downloading blobs |
| [12_path_safety.py](12_path_safety.py) | Defend filenames against bidi-overrides + path traversal |
| [13_security_compare.py](13_security_compare.py) | Compare API keys / tokens in constant time |
| [14_retry.py](14_retry.py) | Wrap Azure/AI calls with tenacity + counter conventions |

### 15 to 20: untrusted input, rate limits and email

| File | Use this if you need to … |
| --- | --- |
| [15_ingress_classifier.py](15_ingress_classifier.py) | Run the four-gate ingress pipeline |
| [16_zip_bomb_defense.py](16_zip_bomb_defense.py) | Reject archives with excessive entries or uncompressed size |
| [17_ratelimit.py](17_ratelimit.py) | Add per-endpoint token-bucket rate limiting to FastAPI |
| [18_notify.py](18_notify.py) | Build sender and developer emails without leaking forensics |
| [19_subscription.py](19_subscription.py) | Renew Graph webhook subscriptions in a SIGTERM-responsive loop |
| [20_pdf_sanitize.py](20_pdf_sanitize.py) | Strip JavaScript / OpenAction from untrusted PDFs |

### 21 to 26: Service Bus, identity and webhooks

| File | Use this if you need to … |
| --- | --- |
| [21_consumer_wrapper.py](21_consumer_wrapper.py) | Route Service Bus messages to DLQ or abandon |
| [22_identity.py](22_identity.py) | Pick the right Azure credential without hardcoding defaults |
| [23_audit_logs.py](23_audit_logs.py) | Emit audit lines with masking + truncation + ISO-8601 timestamps |
| [24_failclose.py](24_failclose.py) | Fail closed for auth, fail open for features |
| [25_webhook_route.py](25_webhook_route.py) | Wire a Graph-style webhook with handshake, dedup and rate limit |
| [26_sb_lock.py](26_sb_lock.py) | Hold Service Bus message locks across long-running handlers |

### 27 to 34: alerts, health and dead letters

| File | Use this if you need to … |
| --- | --- |
| [27_alerts_dispatcher.py](27_alerts_dispatcher.py) | Send WARN / ERROR / CRITICAL alerts with dedup + escalation |
| [28_global_exception_hooks.py](28_global_exception_hooks.py) | Page on-call for uncaught sync + asyncio exceptions |
| [29_health_probes.py](29_health_probes.py) | Serve `/health/live` and `/health/ready` for Kubernetes |
| [30_fastapi_middleware.py](30_fastapi_middleware.py) | Time every request, suppress probe noise, alert on 5xx |
| [31_heartbeat_watchdog.py](31_heartbeat_watchdog.py) | Watch for a stuck consumer; log a regular heartbeat |
| [32_config_refresh.py](32_config_refresh.py) | Flip `LOG_LEVEL` in App Config without redeploy |
| [33_dlq_digest.py](33_dlq_digest.py) | Send a daily DLQ digest with a summary of pending alerts |
| [34_dlq_resubmit_tokens.py](34_dlq_resubmit_tokens.py) | Issue HMAC-signed action tokens for DLQ resubmit links |

### 35 to 38: AI cost, schedules, metrics and log routing

| File | Use this if you need to … |
| --- | --- |
| [35_openai_tracker.py](35_openai_tracker.py) | Track AI cost + tokens; alert on threshold breach |
| [36_scheduler.py](36_scheduler.py) | Parse 5- or 6-field NCRONTAB into APScheduler CronTrigger |
| [37_metrics_endpoint.py](37_metrics_endpoint.py) | Expose latency + counters + AI usage at `/api/metrics` |
| [38_logging_transports.py](38_logging_transports.py) | Toggle console / App Insights / Sumo Logic via registry |

### 39 and 44 to 46: v3 features

| File | Use this if you need to … |
| --- | --- |
| [39_v3_transports.py](39_v3_transports.py) | Choose among all ten logging transports |
| [44_db_outbox_email.py](44_db_outbox_email.py) | Combine a SQLAlchemy session, transactional outbox and ACS email drain |
| [45_http_client.py](45_http_client.py) | Use a hardened `requests` session with retry + correlation headers |
| [46_scaffold_cli.py](46_scaffold_cli.py) | Copy Terraform/Bicep/Helm/GitOps templates from the CLI or Python |

The seven transports that v3 added, shown in 39, are `panther`, `file`, `blob`, `sql`, `nosql`,
`adx` and `event_hubs`. Example 46 shows both the `vibey-bootstrap` CLI and its Python API.

Numbers 40 to 43 were reserved during planning and never used.

## What each example needs installed

One command covers every example:

```bash
pip install 'vibey-engine[bootstrap-all]'
```

Most examples need only the base install. The table lists the others, with the per-feature extra
that each one used to name. `vibey-engine` does not declare those names, so install
`bootstrap-all` instead.

| Example | Former extra |
| --- | --- |
| 14_retry | `[retry]` |
| 17, 25, 29 to 30, 37 | `[fastapi]` |
| 20_pdf_sanitize | `[pdf-safety]` |
| 32, 36 | `[scheduler]` |
| 38 | `[transports]`, and `[sumologic]` for Sumo |
| 39 | `[logging-all]` or per-transport extras |
| 44 | `[db]`, `[email]` |
| 45 | `[http]` |

Example 44 also needs three environment variables: `DATABASE_URL`, and the `ACS_*` pair
`ACS_CONNECTION_STRING` and `ACS_SENDER_ADDRESS`.

Example 46 needs only the base install, which includes the `vibey-bootstrap` console script.

## By tier

| Tier | Examples |
| --- | --- |
| Tier 1 (stdlib only) | 01 to 13, 22 to 24 |
| Tier 2 (opt-in) | 14 to 19, 27 to 32, 38 |
| Tier 3 (advanced) | 20 to 21, 25 to 26, 33 to 37 |
| v3 (3.0.0) | 39, 44 to 46 |

## End-to-end app templates

- [e2e_azure_function.py](e2e_azure_function.py): an Azure Function with lazy bootstrap,
  correlation, `@traced` and audit.
- [e2e_fastapi_pipeline.py](e2e_fastapi_pipeline.py): FastAPI with a Graph webhook, health and
  metrics.
- [e2e_aks_sb_worker.py](e2e_aks_sb_worker.py): an AKS Service Bus consumer with heartbeat and
  SIGTERM handling.

Add `--dry-run` to run one without Azure:

```bash
python examples/bootstrap/e2e_azure_function.py --dry-run
```

v3 also has AKS helpers: `build_info`, `install_sigterm_handler` and leader election. See
[the v3 additions in USAGE.md](../../docs/bootstrap/USAGE.md#v300-additions-2026-06-29) and
[MIGRATING-TO-V3.md](../../docs/bootstrap/migrating/to-v3.md).

## Contributing

When you add a module to `src/vibey/infrastructure/bootstrap/`, add a numbered example and a row
in the **Reading order** tables above.

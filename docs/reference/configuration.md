---
description: "Every vibey.toml table and key: its type and default, which file it is read from, who may set it, the code that reads it, and the environment variables that override it."
---

# Configuration reference: `vibey.toml`

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** `vibey.toml` is optional: with none, every default on this
> page applies. Before you set a key, find its table in [Where each table is read](#what-is-read-at-runtime-today):
> it names the file vibey reads (your own, this folder's, or the project's), who may set it, and
> whether the key does anything today. Several keys are accepted and then ignored; the table says
> which. Environment variables are at [Environment variables](#environment-variables).

**Which file wins?** Your own file holds the powers. A project's file is copied into the
project's record for some tables, may only make your rules stricter for others, and is never read
for the rest. Where a `VIBEY_*` variable exists for a key, it beats both files. Read the last
column of the [table](#what-is-read-at-runtime-today) before editing: a few keys are accepted and
then ignored.

## The files vibey reads

vibey reads `vibey.toml` from three places, and never merges them into one document:

| File | Where it is | Who it belongs to |
|---|---|---|
| **Your own file** | Your configuration folder: `~/Library/Application Support/vibey/vibey.toml` on macOS, `$XDG_CONFIG_HOME/vibey/vibey.toml` (else `~/.config/vibey/vibey.toml`) elsewhere (`infrastructure/engine/services/user_config_folder.py`). | You. It holds the powers: the hub's settings, web budgets, loop capabilities, run-input limits, ACP grants. |
| **This folder's file** | `./vibey.toml`, in the folder a command runs in. | Whoever wrote that folder, which may be a cloned repository. |
| **The project's file** | `<repo>/vibey.toml`, at the root of the checkout `vibey new --repo` names (default `.`). | The repository. `vibey new` copies some of its tables into the project's stored record, once. |

A file that is not your own -- this folder's or a project's -- may only narrow what your own file
grants ([ADR-0101](../architecture/decisions/0101-the-acp-agent-and-self-installing-services.md)):
`[acp]`, `[hub] agent_scopes`, `[web]` and `[loops] disable` follow that rule, and `[inputs]`
is never read from a project at all.

The schema of the core tables is `VibeyConfig` and `parse_config` in
[`src/vibey/domain/engine/services/config.py`](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/domain/engine/services/config.py);
[`src/vibey/infrastructure/engine/services/config_loader.py`](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/infrastructure/engine/services/config_loader.py)
loads it. The newer tables (`[hub]`, `[web]`, `[loops]`, `[inputs]`, `[acp]`, `[supervisor]`,
`[failover]`, `[sabbath]`, `[eternity]`, `[host_health]`) have loaders of their own, named in each row below.

## Where each table is read { #what-is-read-at-runtime-today }

"Live" means a running vibey reads the key and acts on it. "Parsed only" means the key is
type-checked when the file is parsed and then never read: it is **accepted and currently has no
effect**. "Copied" means `vibey new` copies the table from the project's file into the project's
stored record, where the worker reads it; editing the file afterwards changes nothing for that
project.

| Table | File | Who may set it | Read by | Status |
|---|---|---|---|---|
| [`[project]`](#project) | This folder's | Anyone | `parse_config`, through `build_app` | Parsed only, but `name` is required: a `./vibey.toml` with no `[project] name` fails the whole-file parse, and `build_app` then skips the file ([below](#how-the-whole-file-is-parsed)). `vibey new` takes the name and repo from its arguments. |
| [`[isolation]`](#isolation) | The project's | The repository | `vibey new` copies; the worker reads | Copied, and live: `container` and `vm` change where sessions run. `allow_push` is parsed only. |
| [`[budget]`](#budget) `max_*` | This folder's | Anyone | `parse_config` | Parsed only. The live caps are the project's [per-cycle caps](#per-cycle-caps-max_cycle_dollars-max_cycle_turns). |
| [`[budget] ultra_no_cap`](#budget) | `./vibey.toml`, or `--toml` | `vibey budget no-cap` and `cap` write it | `infrastructure/engine/services/vibey_toml_budget_declaration.py` (writes) | A record only: the worker reads the `UltraNoCapChanged` ledger event, never this key. |
| [`[engines]`](#engines) `enabled`, `weights` | This folder's | Anyone | `parse_config` | Parsed only: validated, then ignored. The pool comes from the local-engine switches and `--engines`; the weights from the engine descriptors. |
| [`[engines]`](#engines) dispatch keys and [`[engines.slots]`](#enginesslots) | The project's | The repository | `vibey new` copies; the worker reads (`EngineDispatchConfigLoader`) | Copied. `VIBEY_ENGINES_*` overrides three of them. |
| [`[engines]`](#engines) `max_run_minutes` | The project's record | — | The worker (`bootstrap._engine_run_deadline`) | Read from the record, which `vibey new` never writes it to: set `VIBEY_ENGINE_MAX_RUN_MINUTES`. |
| [`[engines] invocation`](#engine-invocation) | This folder's, or the environment | Anyone | `build_app` | Live. |
| [`[loop_services]`](#loop-services) | The loop service's folder, or the environment | Anyone | `vibey loop-service`; the worker in service mode | Live. |
| [`[engines.evidence]`](#enginesevidence) | This folder's, or the environment | Anyone | `build_app` (engine selection) | Live. |
| [`[measure]`](#measure) | This folder's, or the environment | Anyone | `build_app`; `vibey worker`, `vibey measure` | Live. |
| [`[queue]` `backend`, `[queue.rabbitmq]`](#queue-backend) | This folder's, or the environment (`backend` only) | Anyone | `build_app` | Live. |
| [`[engines.claudeloop_local]`](#enginesclaudeloop_local) | This folder's | Anyone | `vibey doctor`, `vibey loops` (`LocalEngineSettings`) | Live for those two. The worker reads the record, which nothing writes it to. |
| [`[test_harness]`](#test_harness) | The tested directory's (or `--config`) | Anyone | `vibey test`, `vibey test-harness`, the pytest plugin in `queue` mode, engine composition | Live. |
| [`[phases.*]`](#phasesdesign-phasesbuild-phasesreview) | This folder's | Anyone | `parse_config` | Parsed only. |
| [`[provision]`](#provision) | This folder's | Anyone | `parse_config` | Parsed only. |
| [`[deploy]`](#deploy) | The project's | The repository | `vibey new` copies; the worker and deployment handlers read `target` and `iac` | Copied, and live, except `enabled`. The deployment opt-in is REVIEW's `choice` gate. |
| [`[notifications]`](#notifications) | The project's; `sweep_interval_seconds` from this folder's | The repository | `vibey new` copies; `build_app` reads the sweep interval | Copied, and live. |
| [`[telemetry]`](#telemetry) | `enabled`: the project's. `max_spans`, `max_samples`, `[telemetry.otlp]`: this folder's (the caps also the environment) | The repository; anyone for the caps | `vibey new` copies `enabled`; `build_app` reads the rest once per process | Live. `export_path` is parsed only. |
| [`[media]`](#media) | The project's | The repository | `vibey new` copies; the `visual.media.*` handlers read | Copied, and live. |
| [`[visual]`](#visual) | The project's | The repository | `vibey new` copies; the review and regenerate handlers and `vibey visual accept` read | Copied, and live. |
| [`[features]`](#features) | This folder's | Anyone | `vibey doctor`, `vibey loops` (`LocalEngineSettings`) | Live for those two. The worker reads the record, which nothing writes it to, so use `VIBEY_FEATURE_*`. |
| [`[qwenloop]`](#qwenloop) | This folder's | Anyone | `parse_config` | Parsed only. The runner reads its own `config.toml`. |
| [Surface tables](#operational-surfaces-sovereign-defaults-declared-only-paid-relays) and [`[surfaces]`](#surfaces) | This folder's, or the environment | Anyone | `build_app` (`StartupConfigResolver`) | Live. |
| [`[queue.priority]`](#queuepriority) | The project's, at its repository root | The account that owns the file | `QueuePriorityService` (`infrastructure/engine/models/queue_priority_grant.py`) | Live, read fresh on every request. |
| [`[queue.reap]`](#queuereap), [`[queue.defect]`](#queuedefect) | This folder's, or the environment | Anyone | `build_app` | Live. A malformed `[queue]` fails the start even when the rest of the file is skipped. |
| [`[design.interview]`](#designinterview) | The project's | The repository | `vibey new` copies; the `design.interview` handler reads | Copied. `vibey new --design-default-scope` overrides it. |
| [`[design.research]`](#designresearch) | This folder's, or the environment | Anyone | `build_app` | Live. `vibey new` also copies it, but the copy is not read. |
| [`[design.corpus]`](#designcorpus) | This folder's | The repository | `build_app` | Live. |
| [`[build.slicing]`](#buildslicing) | The project's | The repository | `vibey new` copies; `build.decompose` reads | Copied. |
| [`[publish]`](#publish) | The project's | The repository | `vibey new` copies; the REVIEW handler reads | Copied. |
| [`[verify]`](#verify) | The project's record | — | The worker (`bootstrap._independent_review_required`) | Parsed only from a file: `vibey new` never copies `[verify]`, so declaring it in `vibey.toml` does nothing. |
| [`[gates]`](#gates), [`[engine_environment]`](#engine_environment), [`[human_gates]`](#human_gates) | The project's | The repository | `vibey new` copies and validates; the worker reads | Copied. |
| [`[ledger]`](#ledger) | The project's | The repository | `vibey new` copies and validates; the worker reads | Copied. |
| [`[hub]`](#hub) | `vibey serve`: this folder's. Every other command: your own | You; a folder may only narrow `agent_scopes` | `infrastructure/engine/controllers/hub_settings_loader.py` | Live. |
| [`[web]`](#web) | Your own | You; a folder may only tighten | `infrastructure/engine/services/web_tool_settings_loader.py` | Live. |
| [`[loops]`](#loops) | Your own | You; a project may only `disable` | `application/engine/services/loops_bundle_settings.py` | Live. |
| [`[inputs]`](#inputs) | Your own | You alone | `application/engine/services/run_inputs_settings_loader.py` | Live. A project's `[inputs]` is never applied. |
| [`[acp]`](#acp) | Your own; the hub reads `sessions_max` and `session_events_max` from this folder's | You; a project may only narrow | `infrastructure/engine/services/acp_settings_loader.py` | Live. |
| [`[supervisor]`](#supervisor) | `install`: the project's (or `--config`). `status`, `doctor`: this folder's. `vibey acp`: your own | Depends on the command | `infrastructure/engine/services/supervisor_settings_loader.py` | Live. |
| [`[failover]`](#failover) | The worktree's (or `--config`); a project worker reads its repository's | Anyone | `vibey driver` and the full worker (`infrastructure/engine/services/failover_settings_loader.py`) | Live. |
| [`[sabbath]`](#sabbath) | This folder's (this machine's own file, never committed) | Anyone | `vibey` commands (`infrastructure/engine/services/host_sabbath_gate.py`) | Live. |
| [`[eternity]`](#eternity) | This folder's | Anyone | `vibey worker`, `vibey eternity` (`infrastructure/engine/services/host_eternity_gate.py`) | Live. |
| [`[host_health]`](#host_health) | This folder's | Anyone | `vibey doctor` (`cli/engine/services/host_health_doctor.py`) | Live. |
| `[local_models]` | `.vibey-gh.toml`, not `vibey.toml` | The repository | `vibey-gh slots` | See [below](#local_models). |
| `skills_context`, `review` | The project's record only | Not a `vibey.toml` table | The worker | See [Skills context](#skills_context) and [Automated review checks](#review). |

A table this page does not name is ignored by `parse_config`, and by every other loader too.

## How a project record is written

The project record is written once, at creation, by one of two paths:

- **`vibey new`** (see the [CLI reference](cli.md)): `--max-cycles` is stored
  in the `project.max_cycles` column; `--max-cycle-dollars`,
  `--max-cycle-turns`, `--skills-context-mode` and `--skills-context-budget`
  are stored in the `config` JSON as `max_cycle_dollars`, `max_cycle_turns`
  and `skills_context` (the last only when the mode is not `off`). When the checkout
  `--repo` names contains a `vibey.toml`, these tables are copied into that same JSON record
  (`RUNTIME_CONFIG_KEYS` in `infrastructure/engine/services/config_loader.py`): `[notifications]`,
  `[telemetry]`, `[gates]`, `[engine_environment]`, `[design]`, `[build]`, `[human_gates]`,
  `[publish]`, `[isolation]`, `[deploy]`, `[loop_profile]`, `[media]`, `[visual]` and [`[ledger]`](#ledger), plus `[engines]`'s [dispatch keys](#engine-dispatch) and nothing else of
  `[engines]`. `--design-default-scope` then overrides `design.interview.default_scope`.
  `[verify]`, `[features]`, `[engines.claudeloop_local]` and `[engines] max_run_minutes` are
  **not** copied.
- **The Kubernetes operator** ([ADR-0025](../architecture/decisions/0025-kubernetes-operator-crd-keda.md)):
  a `VibeyProject` spec's `maxCycles` sets the column (default `10`);
  `repo`, `maxCycleDollars`, `maxCycleTurns` and `skillsContext` are stored in
  the `config` JSON, and `gates`, `engineEnvironment` and `loopProfile` as its `gates`,
  `engine_environment` and [`loop_profile`](#loop-profiles) objects (validated the same way).
  `spec.engines` is stored as
  a flat `engines` list that nothing reads back yet.

`vibey new` validates what it copies before the project exists: `parse_config` checks the
copied tables (under a placeholder project name), and the gate runner, the engine-environment
policy and the gate-timeout policy check their own tables. A schema violation stops `vibey new`
with a `ConfigError` ([E0005](errors.md#e0005), exit 3); a file that is not valid TOML, or a
forbidden `[gates]` or `[engine_environment]` entry, stops it with `vibey.toml: ...` and exit 2.
The Kubernetes operator does not pass through `parse_config`.

One command updates any of these values on an existing project, and only two of them:
`vibey budget set` and `vibey budget clear` rewrite `max_cycle_dollars` and `max_cycle_turns` (see
[Per-cycle caps](#per-cycle-caps-max_cycle_dollars-max_cycle_turns)). No command
changes the rest after creation. The operator applies its spec at creation only,
so later edits to a `VibeyProject`'s `maxCycleDollars` or `maxCycleTurns` change
nothing; use `vibey budget`.

## How the whole file is parsed { #how-the-whole-file-is-parsed }

Every command that opens the queue (`bootstrap.build_app`) reads `./vibey.toml` through
`StartupConfigResolver` (`infrastructure/engine/services/config_loader.py`):

1. With a `./vibey.toml`, it overlays the [environment](#operational-surface-environment-variable-overlay)
   and the `VIBEY_FEATURE_*` switches, then runs `parse_config` over the whole document.
2. If that fails for any reason -- a TOML error, a `ConfigError`, a missing `[project] name`, a
   retired engine in `[engines] enabled`, or a `VIBEY_FEATURE_*` value that is not one of `1`,
   `0`, `true`, `false`, `yes`, `no`, `on`, `off` -- it logs
   `ignoring ./vibey.toml, which could not be used (...)` and reads the environment alone.
3. If the environment alone cannot be used either, every surface stays in memory, and the log
   says so. The bus, the reaper and the research policy are then read from the environment's
   overlay variables alone, without the `VIBEY_FEATURE_*` switches; a malformed overlay
   variable (an integer that is not one, a boolean outside the words above) fails the start,
   naming the variable.

A skipped file still decides the reaper: its `[queue]` table is read on its own, and a
malformed `[queue.reap]` or `[queue.defect]` fails the start rather than running the reaper on
defaults. With no `./vibey.toml` at all -- a cluster pod, whose working directory is the
worktrees volume -- the environment alone composes the surfaces, the bus, the reaper and the
research policy (ADR-0056).

So a `./vibey.toml` meant for `build_app` needs a `[project]` table with a `name`:

```toml
[project]
name = "my-app"
```

## Per-cycle caps: `max_cycle_dollars`, `max_cycle_turns`

The budget brake's caps. They are top-level keys of the project's stored
`config`, and that is the only place the brake reads them
(`LedgerBudgetSource.caps_from_config`).

| Key | Type | Unset means | Set by |
|---|---|---|---|
| `max_cycle_dollars` | number above zero | no dollar cap | `vibey new --max-cycle-dollars`, the operator's `spec.maxCycleDollars`, `vibey budget set --max-cycle-dollars` |
| `max_cycle_turns` | integer above zero | no turn cap | `vibey new --max-cycle-turns`, the operator's `spec.maxCycleTurns`, `vibey budget set --max-cycle-turns` |

- **Read at every BUILD session**, not once when a worker starts. A cap changed
  while a worker runs binds its next BUILD session. A project created uncapped
  can be capped without a restart.
- **Uncapped is absence.** `vibey budget clear` removes the key, leaving the config
  as if the cap had never been set. A key that is not a number, or a `true` or
  `false`, is also no cap. It is never a default.
- **Every change is on the ledger.** Each `set` or `clear` that changes a cap
  appends one `BudgetCapChanged` event (`field`, `old`, `new`, `by`, `account`)
  in the same transaction as the config write. `vibey budget --json` reads its
  `history` back from those events. A value set at creation has no event.
- **A grant is not a cap change.** Answering a `budget_exhausted` gate with
  `--raw '{"max_dollars": N}'` raises the cap for that one job and leaves the
  stored cap as it is.

## The local-engine switches and the worker

Neither `vibey new` nor the Kubernetes operator writes a `features` key into the project's
record, so for projects created today the worker finds no stored switch and each local engine
sits at its default — every local engine off, `gptossloop` and `qwenloop` alike (ADR-0064, ADR-0107):
**the `VIBEY_FEATURE_*` variables are the switches that reach the worker.** A `[features]`
table in `vibey.toml` is read only by `vibey doctor` and `vibey loops`.

## Environment variables

These variables configure vibey itself. Where a variable and a `vibey.toml` key both exist, the
variable wins. Engine sessions never inherit them: each engine starts from the allow-list in
[`[engine_environment]`](#engine_environment), and no `VIBEY_*` name can be passed to one. The
[CLI reference](cli.md#environment-variables) lists the variables of individual commands.

| Variable | Read by | Effect |
|---|---|---|
| `VIBEY_PG_URL` | `bootstrap.database_url()` (every command that opens the queue) | The application role's PostgreSQL DSN ([database roles](#database-roles)). Required; there is no default — `vibey` exits with `DatabaseNotConfigured` if it is unset. |
| `VIBEY_PG_MIGRATE_URL` | `vibey migrate` only | The owner's DSN: migrations run on it, and the application role's grants are reconciled from it ([database roles](#database-roles)). Give it to that one command (`VIBEY_PG_MIGRATE_URL=… vibey migrate`); never export it, and nothing else reads it. |
| `VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS` | `bootstrap.build_app()` via `PostgresMigrator.from_environ` (every command that opens the queue) | How long a start waits for another process's migration before failing with `MigrationLockTimeout`, which names the backend pid holding the lock. Seconds, fractions allowed and rounded up to the next millisecond; default `300`; `0` waits indefinitely. Unset or blank means the default; anything that is not a number from `0` to `2147483.647` fails the start with `InvalidMigrationLockTimeout` before the pool opens, rather than falling back. See [the migration lock](../plans/data-model.md#71-the-migration-lock). |
| `VIBEY_KEEP_AWAKE` | `vibey worker` (`HostWakeLock`) | On macOS a worker holds an idle-sleep assertion (`caffeinate -i`) while a job runs. `0` turns this off. It cannot stop a lid-closed sleep on battery. |
| `VIBEY_FEATURE_GPTOSSLOOP` | `vibey worker`, `vibey doctor` and `vibey loops`, through `LocalEngineSettings` (`infrastructure/engine/services/local_engines.py`); also `build_app`'s whole-file parse | Overrides `features.gptossloop`. `1`, `true`, `yes`, `on` (case-insensitive, surrounding whitespace ignored) enable; for `LocalEngineSettings` any other set value — `0` included — disables. `build_app` is stricter: a value outside `1`, `0`, `true`, `false`, `yes`, `no`, `on`, `off` makes it skip `./vibey.toml` and the environment's surface settings both, so every surface stays in memory with only a warning ([how the whole file is parsed](#how-the-whole-file-is-parsed)). When set it wins over both the stored project record and `./vibey.toml`; when neither sets the switch, gptossloop is off (ADR-0107). For the worker, gptossloop on means a gptossloop adapter in the LOCAL tier, preferred first for BUILD ([ADR-0038](../architecture/decisions/0038-local-engines-are-preferred-first.md)). |
| `VIBEY_FEATURE_QWENLOOP` | as `VIBEY_FEATURE_GPTOSSLOOP` | Overrides `features.qwenloop`, with the same values. Off when nothing sets it. Enabling it adds a qwenloop adapter — the same runner on a Qwen model (`qwen3:14b` unless `QWENLOOP_MODEL` names another) — to the LOCAL tier beside gptossloop, and makes the worker and `vibey doctor` print a `note:` that qwenloop runs a Qwen model since ADR-0064. |
| `VIBEY_FEATURE_CLAUDELOOP_LOCAL` | ignored | Repealed by ADR-0137 (sub-doctrine 8.b). Setting it, or `features.claudeloop_local`, switches nothing on and logs a warning once. Declare `claudeloop-local` in [`[engines].enabled`](#engines) instead. |
| `VIBEY_CLAUDELOOP_LOCAL_PROFILE` | `LocalEngineSettings` (`infrastructure/engine/services/local_engines.py`) | Overrides [`[engines.claudeloop_local] profile`](#enginesclaudeloop_local) when set and not empty. For the worker it is the only way to name a profile other than `local`. |
| `VIBEY_LOCAL_MAX_TURNS` | `LocalEngineSettings` (`infrastructure/engine/services/local_engines.py`), for every local runner session it starts | The turn limit each gptossloop or qwenloop session starts with, in place of its per-effort limit: a whole number of at least `1`, or `unlimited` (handed to the runner as `100000`, a count no session reaches). Anything else is refused with a `ConfigError` naming the variable. `vibey worker --local-max-turns` sets it for that worker. Paid engines keep their own limits. |
| `VIBEY_OLLAMA_URL`, `VIBEY_OLLAMA_MODEL`, `VIBEY_SOVEREIGN_MODEL` | The sovereign DESIGN and DECOMPOSE client (`OllamaChatClient.from_environment`), and the endpoint and model the worker hands gptossloop | The local model server (default `http://127.0.0.1:11434`) and the model. The model is `VIBEY_OLLAMA_MODEL`, else the variant `VIBEY_SOVEREIGN_MODEL` names (`heretic` or `stock`), else `heretic`: `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE` (`domain/engine/services/sovereign_model.py`, ADR-0099). `stock` is `gpt-oss:20b`. The other `VIBEY_OLLAMA_*` tuning variables (`_TIMEOUT`, `_CONTEXT`, `_OUTPUT`, `_THINK`, `_RETRY_THINK`, `_RETRY_CONTEXT`, `_TEMPERATURE`, `_FIT`) and `VIBEY_REVISION` are in the [CLI reference](cli.md#environment-variables). |
| `VIBEY_ETERNITY` | `vibey worker` and `vibey eternity` | `1`, `true`, `yes` or `on` turns ETERNITY on; `0`, `false`, `no` or `off` turns it off; overrides [`[eternity] enabled`](#eternity). |
| `VIBEY_SABBATH_ENABLED` | Every check of the Sabbath window (`infrastructure/engine/services/host_sabbath_gate.py`) | `false`, `0`, `no` or `off` declares the Sabbath off for this process; `true`, `1`, `yes` or `on` declares it on. It overrides [`[sabbath] enabled`](#sabbath) either way; unset, the table decides. |
| `VIBEY_INPUTS_ACCESS_KEY`, `VIBEY_INPUTS_SECRET_KEY` | The SeaweedFS run-input store, when a run or `vibey inputs` needs it | The two credentials of a [`[inputs] store = "seaweedfs"`](#inputs) store. These are the default names; `[inputs] access_key_env` and `secret_key_env` name others. Never written to a log, an error or `vibey doctor` output. |
| `VIBEY_LLM_WIRE_LOG` | `vibey` with `-ddd` sets it when unset; the sovereign DESIGN and DECOMPOSE client reads it (`OllamaChatClient.from_environment`); `vibey llm tail` reads it to find the file | Path of the wire log: every request to the local model and its reply as it streams, one JSON object per line (`request`, `chunk`, `response`, `error`), redacted by the ledger's redactor and created readable by its owner alone. Set, the client asks Ollama for a streamed reply (`stream: true`) and writes each piece as it arrives; unset, it makes the one blocking request it always made. `-ddd` sets it to `~/.local/state/vibey/llm-wire.jsonl` unless it is already set, so a path you chose is never overridden. Covers the sovereign providers' traffic to Ollama; a BUILD engine's own conversation is in its run directory's `events.jsonl`. The file is never rotated: remove it when it is large. |
| `VIBEY_CONFORMANCE_POLL_SECONDS` | `vibey doctor --conformance` (`infrastructure/engine/services/conformance_window.py`) | How long conformance waits for an engine's run directory (`meta.json`, `events.jsonl`, `snapshots/latest.json`) to appear before failing `run_dir_shape`, and with it `snapshot_schema`, `done_marker` and `structured_verdict`. Seconds, fractions allowed; unset or blank keeps the default of `30`. A local model on ordinary hardware needs far longer than a hosted engine: raise it for the host, not for the engine. A value that is not a finite number above zero is refused with exit 2, naming the variable, before any engine is started. |
| `VIBEY_BUS_AMQP_URL` | `build_app`, the RabbitMQ queue, surface lanes and callers, `vibey loop-service`, the test harness | The broker's AMQP URL, over [`[bus] amqp_url`](#bus-sovereign-default-rabbitmq). Needed by default, because the surface transport is `queue`. It can carry a password. |
| `VIBEY_BUS_PREFIX`, `VIBEY_QUEUE_BACKEND` | `build_app` | Over `[bus] prefix` and [`[queue] backend`](#queue-backend) (`postgres` or `rabbitmq`). |
| `VIBEY_ENGINE_INVOCATION` | `build_app`, `vibey doctor` | Over [`[engines] invocation`](#engine-invocation): `subprocess` or `service`. |
| `VIBEY_LOOP_SERVICES_ROOT`, `VIBEY_LOOP_SERVICES_STATE_DIR` | `vibey loop-service` and the worker in service mode | Over [`[loop_services]`](#loop-services) `root` and `state_dir`. |
| `VIBEY_MEASURE_<KEY>` | `build_app` | Over each [`[measure]`](#measure) key; lists are comma-separated. |
| `VIBEY_ENGINES_EVIDENCE_<KEY>` | `build_app` | Over each [`[engines.evidence]`](#enginesevidence) key. |
| `VIBEY_VISUAL_MAX_ATTEMPTS` | VISUAL_DESIGN under every provider but `scripted` (`vibey work`, `vibey worker`) | How many model answers the screen inventory judges before the job fails: 1 to 10, default 3. |
| `VIBEY_EVIDENCE_DIR` | `vibey work --provider gptossloop`, `vibey worker --provider gptossloop` | Directory of reading that the sovereign DESIGN provider's research stage draws from ([ADR-0027](../architecture/decisions/0027-sovereign-design-provider.md)). Unset, research refuses rather than inventing a source; what the research job does then is [`[design.research] on_unavailable`](#designresearch) — by default it parks for a person. |
| `VIBEY_ENGINE_MAX_RUN_MINUTES` | `vibey worker`, for every `build.implement` and `build.verify` session (`bootstrap._engine_run_deadline`) | Overrides [`[engines] max_run_minutes`](#engines): the wall-clock limit on one BUILD engine session, in whole minutes. Set, it beats the project's stored config. A value that is not a positive whole number is ignored, never read as "no limit"; the default is `240`. |
| `VIBEY_ENGINES_MODE`, `VIBEY_ENGINES_OVERFLOW_AFTER_SECONDS`, `VIBEY_ENGINES_PAID_DAILY_CAP` | `vibey worker` (`bootstrap._engine_dispatch`, through `EngineDispatchConfigLoader`), and every whole-`vibey.toml` load | Override [`[engines] mode`, `overflow_after_seconds` and `paid_daily_cap`](#engine-dispatch). Set, they beat the project's stored config; empty counts as unset; a value that is not valid for its key fails building that project's worker. No value of `VIBEY_ENGINES_PAID_DAILY_CAP` means "uncapped". |
| `VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE` | `bootstrap.build_app` (every worker), through the environment overlay | Overrides [`[design.research] on_unavailable`](#designresearch): `gate` or `record_gap`, exactly. Set, it beats `./vibey.toml`; empty counts as unset; any other value fails the start. `vibey worker --auto-record-research-gaps` and `vibey worker --autonomous` set it to `record_gap` for that worker; an unattended driver (`scripts/triaged_delivery.py --record-research-gaps`) uses it to opt a worker in without writing a file. |
| `VIBEY_WORKFLOWS_REPOSITORY`, `VIBEY_WORKFLOWS_WORKFLOW`, `VIBEY_WORKFLOWS_REF`, `VIBEY_WORKFLOWS_POLL_SECONDS`, `VIBEY_WORKFLOWS_TIMEOUT_SECONDS` | `vibey -w` and the hub's `/api/v1/workflows/runs` routes (`RemoteWorkflowsSettingsLoader`, `infrastructure/engine/services/remote_workflows_settings.py`) | Where a command sent to the workflows runs and how long to wait for it (ADR-0085): the repository as `OWNER/NAME` (default: the working directory's git remote), the workflow file (default `vibey-remote.yml`), the branch (default: the repository's default branch), seconds between looks (default `10`) and seconds before giving up waiting (default `3600`). A wait that is not a positive number is refused with exit 2; on the hub it leaves the routes answering 503. |
| `VIBEY_SEARXNG_URL`, `VIBEY_SEARXNG_INSTANCE`, `VIBEY_SEARCH_IDENTITY_TTL`, `VIBEY_SEARCH_TIMEOUT`, `VIBEY_SEARCH_RESULTS`, `VIBEY_SEARCH_PROVIDER`, and the Brave key, read in this order: `VIBEY_BRAVE_API_KEY`, `WEBSEARCH_BRAVE_API_KEY`, `BRAVE_SEARCH_API_KEY` (`infrastructure/engine/services/search.py`) | `vibey search`, `vibey worker`, `vibey doctor`, the sovereign DESIGN research stage (`WebSearchSettings.from_environment`) | Web search, local first: the local SearXNG (default `http://127.0.0.1:28180`), which must prove on `/config` that it is one (and, with `VIBEY_SEARXNG_INSTANCE`, the expected one), and Brave only as a backup when it fails. Your own environment only: no `vibey.toml` key, project or user, sets any of them, so a project cannot point search elsewhere or supply a key. `VIBEY_SEARCH_PROVIDER=brave` is refused. Every value and default is in [local first search](cli.md#local-first-search). |
| `VIBEY_STATE_REPOSITORY`, `VIBEY_STATE_BRANCH`, `VIBEY_STATE_PATH`, `VIBEY_STATE_PG_URL`, `VIBEY_STATE_KEY`, `VIBEY_STATE_KEY_FILE`, `VIBEY_STATE_CONFLICTS`, `VIBEY_STATE_ATTEMPTS` | `vibey state` (`StateSyncSettingsLoader`, `infrastructure/engine/services/state_sync_settings_loader.py`) | Where the sealed state lives, which database it syncs, the key, the conflict rules and the retries ([State sync](#state-sync), ADR-0086). |

### Database roles { #database-roles }

The ledger is append-only by the database
([ADR-0055](../architecture/decisions/0055-the-ledger-is-append-only-by-the-database.md)).
Triggers refuse every `UPDATE`, `DELETE` and `TRUNCATE` of `event` and its partitions,
even by the owner. The application connects as a role that could not rewrite the ledger
anyway. There are two roles and two DSNs:

| Role | DSN | Holds |
|---|---|---|
| The owner | `VIBEY_PG_MIGRATE_URL` | Every table. Runs migrations and reconciles grants, nothing else: `vibey migrate`, run by hand or as the chart's `migrate` init container. No other command reads this variable, so no worker, engine session or gate command ever holds the owner's DSN. |
| The application role | `VIBEY_PG_URL` | Exactly `APP_ROLE_GRANTS` (`infrastructure/engine/repositories/ledger_guard.py`). On `event` that is `SELECT` and `INSERT`. It holds no `DELETE` or `TRUNCATE` anywhere, owns nothing, and is not a superuser. Every worker, CLI command, operator and KEDA scaler connects as it. |

`build_app()` never reads the owner's DSN:

- When the application's role may migrate (a superuser, or a member of the migration
  catalog's owner), it migrates as that role. This is a single-DSN install.
- Otherwise it only verifies the schema, and refuses to start while migrations are pending
  (`SchemaNotMigrated`): run `vibey migrate` first.

**Upgrading a single-DSN install.** Existing installs connect as one role, usually a
superuser. They keep running, but `vibey doctor` fails `ledger-guard`, `vibey worker`
prints `error: ledger guard NOT in force` on every start, and `vibey migrate` exits 1,
until the roles are split:

1. Set `VIBEY_PG_URL` to the same server with a new role and password, for example
   `postgresql://vibey_app:<password>@host:5432/vibey`.
2. Run `VIBEY_PG_MIGRATE_URL=<the DSN you use today> vibey migrate`, giving the owner's DSN
   to that one command rather than exporting it. It creates `vibey_app` (from the DSN's
   password) if it does not exist, grants it exactly the declared privileges, and prints
   `ledger guard in force`.
3. Remove the owner's DSN from every other environment: a worker, an engine session or a
   gate command that holds it can disable the triggers.
4. Run `vibey doctor`, and require scram-sha-256 for every connection (sub-doctrine 10.j,
   ADR-0061): never `trust`, `peer`, `ident`, `md5` or a password in clear. The split
   protects the ledger only once `local-auth` passes. `SECURITY.md` §7 gives the required
   `pg_hba.conf` lines.

With the Helm chart this is `postgres.appRole` (default `vibey_app`) and, for an external
database, `dsn.existingSecretKey` (the application's DSN) with
`dsn.existingSecretMigrateKey` (the owner's). `existingSecretMigrateKey` is empty by
default, which is a single-DSN install.

### State sync { #state-sync }

[`vibey state`](cli.md#vibey-state) keeps this database and a sealed copy of it on a branch
of the repository the same, in both directions
([ADR-0086](../architecture/decisions/0086-state-sync.md)). Every setting is an environment
variable, read by `StateSyncSettingsLoader` (`infrastructure/engine/services/state_sync_settings_loader.py`). Surrounding
whitespace is ignored, and an empty value means the default. There is no `vibey.toml` table:
under the supervisor, set them in [`state_sync_env_file`](#supervisor).

| Variable | Default | Effect |
|---|---|---|
| `VIBEY_STATE_REPOSITORY` | empty: the working directory's GitHub repository (`gh repo view`) | The repository whose branch holds the state, as `OWNER/NAME`. Also the macOS keychain account the key is kept under; empty, that account is `default`. |
| `VIBEY_STATE_BRANCH` | `vibey-state` | The branch the sealed state lives on. It holds one file and nothing else. A name that starts with `-`, or holds `..` or a space, is refused (exit 2). |
| `VIBEY_STATE_PATH` | `state.vibey` | The file on that branch. |
| `VIBEY_STATE_PG_URL` | `VIBEY_PG_URL` | The database to sync. The sync writes every synced table and its own watermark, `state_sync`, which the application role is not granted ([database roles](#database-roles)), so give it its own DSN rather than widening the one the worker holds. Neither set: exit 2. |
| `VIBEY_STATE_KEY` | empty: the keychain, then `VIBEY_STATE_KEY_FILE` | The key itself: 32 bytes as base64url, padding optional. A runner gets it from the repository's `VIBEY_STATE_KEY` secret. |
| `VIBEY_STATE_KEY_FILE` | `$XDG_CONFIG_HOME/vibey/state.key`, else `~/.config/vibey/state.key` | Where the key is kept when there is no keychain. Refused while its group or others can read it: `chmod 600` it. |
| `VIBEY_STATE_CONFLICTS` | empty: the declared rules | Overrides for the conflict rule of a row both ends changed differently, as `table=rule,table=rule`. A rule is `newest`, `mine`, `theirs` or `refuse`. An unknown table, an unknown rule, or a rule other than `refuse` on `event`, which is append-only, is refused (exit 2). |
| `VIBEY_STATE_ATTEMPTS` | `5` | How many times one sync starts again when the database or the branch moved under it. A whole number, at least 1. |

The key is looked for in `VIBEY_STATE_KEY`, then the macOS keychain (service
`dev.vibey.state`), then `VIBEY_STATE_KEY_FILE`. `vibey state key --new` makes one where it
would be found first on this machine: the keychain on macOS, the key file elsewhere. It
refuses while a key exists anywhere, because replacing a key makes every state sealed under
it unreadable.

The declared rules (`TABLES` in `domain/engine/services/state_sync_support.py`) are:

| Rule | Tables |
|---|---|
| `newest`, by `updated_at` | `project`, `job`, `triaged_ticket` |
| `newest`, by `answered_at` | `human_gate` |
| `mine` | `engine_health`, `rotation_cursor` |
| `refuse` | `job_dependency`, `work_item`, `open_item`, `handoff`, `artifact`, `budget_ledger` |
| none: append-only | `event`. Divergence is reported, never resolved. |

`newest` keeps the row with the later time. A missing time counts as the oldest. Equal
times, a time with an offset against one without, or a row deleted at one end and changed
at the other are conflicts. `mine` keeps this database's row and `theirs` the branch's,
deletion included. Any conflict stops the sync, which then writes nothing at either end.
`schema_migration`, `event_seq` and `state_sync` are never synced.

#### From any workflow { #state-sync-from-any-workflow }

Any GitHub workflow can open the state, use it with `vibey`, and hand it back, with the
composite action `.github/actions/vibey-state` and the reusable workflow
`.github/workflows/vibey-state-write.yml`. The action runs `scripts/vibey_state_action.py`.

Whether a run may open it at all is decided by one gate (`StateGate`). It needs the
`VIBEY_STATE_KEY` secret, and either a private repository or a public one that declares so
in `.github/vibey-state.toml`:

```toml
[state]
public = true
```

Without the file, or with `public = false`, a public repository never decrypts the state:
`open` says why, opens nothing, and the job goes on. Any other table or key, or a `public`
that is not `true` or `false`, is refused by name (exit 2). **On a public repository,
whatever a workflow prints from the decrypted state is public.** This repository declares
`public = true`; its operator accepted that ([ADR-0086](../architecture/decisions/0086-state-sync.md)).

| Step | What it does | Outputs |
|---|---|---|
| `open` | Gives the job a database: `pg-url` (an owner's DSN, as from `services: postgres`), or else the runner's preinstalled PostgreSQL, started for the job. Migrates it, fills it with `vibey state sync --no-push`, and sets `VIBEY_PG_URL` (the application role) and `VIBEY_STATE_PG_URL` (the owner) for the job's later steps. | `opened` |
| `close` | Exports the state, sealed, and uploads it as an artifact unique to the run and job (`artifact` names another), kept one day. With `push: "true"`, in a job that already holds `contents: write`, syncs the branch directly instead. | `state`, `artifact`, `path`, `pushed` |
| `write-back` | What the reusable workflow runs: a fresh database, `vibey state import`, then `vibey state sync`. | none |

The action's inputs are `step`, `key` (pass `${{ secrets.VIBEY_STATE_KEY }}`), `token`
(default `github.token`), `pg-url`, `app-pg-url` (default: derived from `pg-url`), `push`,
`file`, `artifact` and `python-version` (`3.12`). They reach the script through `env:`, and
every state command runs with the system basics, `VIBEY_STATE_*`, the key, the repository and
the token, never the runner's whole environment. A workflow that keeps its own jobs read-only
lets the reusable workflow, whose one job holds `contents: write`, write the state back:

```yaml
jobs:
  work:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    outputs:
      state: ${{ steps.close.outputs.state }}
      artifact: ${{ steps.close.outputs.artifact }}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          persist-credentials: false
      - uses: ./.github/actions/vibey-state
        with:
          step: open
          key: ${{ secrets.VIBEY_STATE_KEY }}
      - run: vibey status            # reads and writes the restored database
      - id: close
        uses: ./.github/actions/vibey-state
        with:
          step: close
          key: ${{ secrets.VIBEY_STATE_KEY }}

  write:
    needs: work
    if: needs.work.outputs.state == 'true'
    permissions:
      contents: write
    uses: ./.github/workflows/vibey-state-write.yml
    with:
      artifact: ${{ needs.work.outputs.artifact }}
    secrets:
      VIBEY_STATE_KEY: ${{ secrets.VIBEY_STATE_KEY }}
```

`vibey -w` (`vibey-remote.yml`) uses the same gate and commands, and its `sync-back` job
calls the same reusable workflow. The AI-driven daily lanes do not open the state; any of
them may, by calling the action.

### Operational surface environment variable overlay

Every operational surface key except two can be set or overridden by an environment variable
(`_SURFACE_ENV_VARS` in `infrastructure/engine/services/config_loader.py`). `[bus] mode` and
`[bus] hybrid_concurrency` have no variable: set them in `./vibey.toml`. An environment variable
always takes precedence over the corresponding key in `vibey.toml`. An empty or whitespace-only
value counts as unset. An integer variable (`VIBEY_DOCS_BOOK_ID`, `VIBEY_EMAIL_SMTP_PORT`,
`VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS` and the other integer `VIBEY_SURFACES_*` variables) that is not an integer fails the start, naming the
variable ([how the whole file is parsed](#how-the-whole-file-is-parsed)).

| Variable | Target Table & Key | Description |
|---|---|---|
| `VIBEY_TRACKER_URL` | `[tracker].url` | Plane API endpoint URL |
| `VIBEY_TRACKER_TOKEN` | `[tracker].token` | Plane user or API token |
| `VIBEY_TRACKER_WORKSPACE_SLUG` | `[tracker].workspace_slug` | Plane workspace slug |
| `VIBEY_TRACKER_PROJECT_ID` | `[tracker].project_id` | Plane project UUID |
| `VIBEY_DOCS_URL` | `[docs].url` | BookStack base URL |
| `VIBEY_DOCS_TOKEN_ID` | `[docs].token_id` | BookStack API token ID |
| `VIBEY_DOCS_TOKEN_SECRET` | `[docs].token_secret` | BookStack API token secret |
| `VIBEY_DOCS_BOOK_ID` | `[docs].book_id` | BookStack book integer ID |
| `VIBEY_SECRETS_URL` | `[secrets].url` | OpenBao server URL |
| `VIBEY_SECRETS_TOKEN` | `[secrets].token` | OpenBao access token |
| `VIBEY_FILES_URL` | `[files].url` | Nextcloud WebDAV URL |
| `VIBEY_FILES_USER` | `[files].user` | Nextcloud WebDAV username |
| `VIBEY_FILES_PASSWORD` | `[files].password` | Nextcloud WebDAV password |
| `VIBEY_EMAIL_SMTP_HOST` | `[email].smtp_host` | Postfix/SMTP host |
| `VIBEY_EMAIL_SMTP_PORT` | `[email].smtp_port` | SMTP port (e.g. 587 or 465) |
| `VIBEY_EMAIL_USERNAME` | `[email].username` | SMTP username |
| `VIBEY_EMAIL_PASSWORD` | `[email].password` | SMTP password |
| `VIBEY_EMAIL_FROM` | `[email].from_email` | Sender address |
| `VIBEY_SMS_URL` | `[sms].url` | Kannel sendsms gateway URL |
| `VIBEY_SMS_USERNAME` | `[sms].username` | Kannel sendsms username |
| `VIBEY_SMS_PASSWORD` | `[sms].password` | Kannel sendsms password |
| `VIBEY_SMS_SENDER` | `[sms].sender` | SMS sender ID/number |
| `VIBEY_MESSAGING_URL` | `[messaging].url` | Matrix Synapse URL |
| `VIBEY_MESSAGING_TOKEN` | `[messaging].token` | Matrix access token |
| `VIBEY_MESSAGING_ROOM_ID` | `[messaging].room_id` | Matrix target room ID |
| `VIBEY_CONFIG_STORE_URL` | `[config_store].url` | Infisical URL |
| `VIBEY_CONFIG_STORE_TOKEN` | `[config_store].token` | Infisical token |
| `VIBEY_CONFIG_STORE_PROJECT_ID` | `[config_store].project_id` | Infisical project UUID |
| `VIBEY_CONFIG_STORE_ENVIRONMENT` | `[config_store].environment` | Infisical environment slug |
| `VIBEY_CACHE_URL` | `[cache].url` | Valkey URL (`redis://...`) |
| `VIBEY_BUS_URL` | `[bus].url` | RabbitMQ Management URL |
| `VIBEY_BUS_USERNAME` | `[bus].username` | RabbitMQ username |
| `VIBEY_BUS_PASSWORD` | `[bus].password` | RabbitMQ password |
| `VIBEY_BUS_VHOST` | `[bus].vhost` | RabbitMQ vhost the bus and the reaper are scoped to |
| `VIBEY_BUS_AMQP_URL` | `[bus].amqp_url` | RabbitMQ AMQP URL |
| `VIBEY_BUS_PREFIX` | `[bus].prefix` | Prefix of every exchange and queue vibey declares |
| `VIBEY_QUEUE_BACKEND` | `[queue].backend` | `postgres` or `rabbitmq` |
| `VIBEY_ENGINE_INVOCATION` | `[engines].invocation` | `subprocess` or `service` |
| `VIBEY_LOOP_SERVICES_ROOT` | `[loop_services].root` | Root a run's working directory must be under |
| `VIBEY_LOOP_SERVICES_STATE_DIR` | `[loop_services].state_dir` | Where a loop service keeps its state |
| `VIBEY_BLOB_URL` | `[blob].url` | Garage S3 URL |
| `VIBEY_BLOB_ACCESS_KEY` | `[blob].access_key` | Garage S3 access key |
| `VIBEY_BLOB_SECRET_KEY` | `[blob].secret_key` | Garage S3 secret key |
| `VIBEY_BLOB_REGION` | `[blob].region` | Garage S3 region |
| `VIBEY_SIEM_URL` | `[siem].url` | Wazuh indexer endpoint |
| `VIBEY_SIEM_USERNAME` | `[siem].username` | Wazuh indexer username |
| `VIBEY_SIEM_PASSWORD` | `[siem].password` | Wazuh indexer password |
| `VIBEY_SIEM_INDEX` | `[siem].index` | Wazuh index name |
| `VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS` | `[surfaces].adapter_timeout_seconds` | Seconds each surface adapter waits on one network call |
| `VIBEY_SURFACES_TRANSPORT` | `[surfaces].transport` | `queue` (the default) or `direct` |
| `VIBEY_SURFACES_READ_TIMEOUT_SECONDS` | `[surfaces].read_timeout_seconds` | Read timeout of a queued surface call |
| `VIBEY_SURFACES_WRITE_TIMEOUT_SECONDS` | `[surfaces].write_timeout_seconds` | Write timeout of a queued surface call |
| `VIBEY_SURFACES_OPERATION_TIMEOUT_SECONDS` | `[surfaces].operation_timeout_seconds` | Bound on one lane operation |
| `VIBEY_SURFACES_DELIVERY_LIMIT` | `[surfaces].delivery_limit` | Deliveries before a lane message is dead-lettered |
| `VIBEY_SURFACES_READ_PREFETCH` | `[surfaces].read_prefetch` | Reads a lane takes at once |
| `VIBEY_SURFACES_LANE_RETUNE_SECONDS` | `[surfaces].lane_retune_seconds` | How often a lane retunes its read concurrency |
| `VIBEY_SURFACES_INLINE_MAX_BYTES` | `[surfaces].inline_max_bytes` | Largest payload sent inline |
| `VIBEY_SURFACES_CACHE_MEMO_MAX_ENTRIES` | `[surfaces.cache].memo_max_entries` | Entries in the cache surface's in-process memo |

The queue reaper's keys have the same overlay, and the same precedence
([`[queue.reap]`](#queuereap)). A boolean takes `1`, `true`, `yes` or `on` and `0`, `false`,
`no` or `off`, in any case; anything else fails the start, naming the variable.

| Variable | Target Table & Key |
|---|---|
| `VIBEY_QUEUE_REAP_ENABLED` | `[queue.reap].enabled` |
| `VIBEY_QUEUE_REAP_INTERVAL_SECONDS` | `[queue.reap].interval_seconds` |
| `VIBEY_QUEUE_REAP_LEASE_GRACE_SECONDS` | `[queue.reap].lease_grace_seconds` |
| `VIBEY_QUEUE_REAP_STALE_READY_SECONDS` | `[queue.reap].stale_ready_seconds` |
| `VIBEY_QUEUE_REAP_DEAD_LETTER_MIN_DEPTH` | `[queue.reap].dead_letter_min_depth` |
| `VIBEY_QUEUE_REAP_DEAD_LETTER_PEEK_LIMIT` | `[queue.reap].dead_letter_peek_limit` |
| `VIBEY_QUEUE_REAP_OWNED_QUEUE_PATTERN` | `[queue.reap].owned_queue_pattern` |
| `VIBEY_QUEUE_REAP_DEAD_LETTER_QUEUE_PATTERN` | `[queue.reap].dead_letter_queue_pattern` |
| `VIBEY_QUEUE_REAP_POLICY_NAME` | `[queue.reap].policy_name` |
| `VIBEY_QUEUE_REAP_POLICY_PRIORITY` | `[queue.reap].policy_priority` |
| `VIBEY_QUEUE_REAP_CONSUMER_TIMEOUT_SECONDS` | `[queue.reap].consumer_timeout_seconds` |
| `VIBEY_QUEUE_REAP_DELIVERY_LIMIT` | `[queue.reap].delivery_limit` |
| `VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES` | `[queue.defect].identical_failures` |
| `VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE` | `[design.research].on_unavailable` |
| `VIBEY_TELEMETRY_MAX_SPANS` | `[telemetry].max_spans` |
| `VIBEY_TELEMETRY_MAX_SAMPLES` | `[telemetry].max_samples` |

## Schema semantics

`domain/engine/services/config.py` is a pure, stdlib-only module with no filesystem access
of its own (reading the file is an infrastructure concern). Every table
below is optional; omit any of them and the listed defaults apply.

**What `parse_config` checks.** The Type column is the intended shape, and `parse_config`
checks most of it:

- **Types.** Every key is type-checked except `[budget].*`, `[phases.*].engines` (not even
  checked to be a list: a bare string is split into single-character engine ids),
  `[phases.*].parallelism`, the elements of `[provision].plugins`, and
  the values of `[engines].weights`; those are stored as written.
- **Ranges, and `true` refused where a number is meant.** These apply to `[notifications]`,
  `[telemetry]` (`max_spans`, `max_samples`), `[surfaces]`, `[queue.reap]`, `[queue.defect]`,
  `[build.slicing]`, the `[engines]` dispatch keys and `[engines.slots]`,
  `[engines.claudeloop_local] context_window`, `[bus] hybrid_concurrency`, `[docs] book_id` and
  `[email] smtp_port`. `[qwenloop]` checks its ranges (`idle_timeout_seconds ≥ 0`,
  `startup_timeout_seconds > 0`, `context_window > 0`) but still accepts `true` for its
  integers, and so does `[project] max_cycles` (`max_cycles = true` is accepted).
- **Unknown keys.** Refused in `[publish]`, `[queue.reap]`, `[queue.defect]`, `[design]` and its
  two tables, and `[build]` and `[build.slicing]`. Silently ignored in every other table
  `parse_config` reads, so a misspelt key there does nothing and says nothing.
- **Unknown tables.** Ignored by `parse_config`. The tables other loaders read (`[hub]`, `[web]`,
  `[loops]`, `[inputs]`, `[acp]`, `[supervisor]`, `[failover]`, `[sabbath]`, `[host_health]`)
  refuse their own unknown keys, except `[host_health]`.

Engine names: an unknown engine name in `[engines].enabled` or as a key of
`[engines].weights` fails validation with a `ConfigError` naming the offending
path, as does a local engine in `[engines].enabled` or any `[phases.*].engines`
list while its switch is off: `qwenloop` before `features.qwenloop = true` (the
message adds that qwenloop runs a Qwen model since ADR-0064 and that the gpt-oss
engine it used to be is `gptossloop`), and `gptossloop` while
`features.gptossloop = false`. `[phases.*].engines` entries are
otherwise not validated — unknown names and engines outside
`[engines].enabled` are accepted as written — and `[engines].weights` may name
a local engine whose switch is off. Unknown tables (for example
`[skills_context]`) are silently ignored. `parse_config` runs in two places: over the whole
`./vibey.toml` in `build_app` ([how the whole file is parsed](#how-the-whole-file-is-parsed)),
and over the tables `vibey new` copies.

## `[project]` { #project }

Parsed only. `build_app` needs `name` for the whole-file parse to succeed; nothing reads the
values.

| Field | Type | Default | Notes |
|---|---|---|---|
| `name` | string | *required* | Required by `parse_config`: a `./vibey.toml` without it is skipped by `build_app`. The value is not used: `vibey new NAME` names the project. |
| `repo` | string | `"."` | Accepted and currently without effect. `vibey new --repo` names the checkout. |
| `max_cycles` | integer | `10` | Accepted and currently without effect. Not range-checked, and `true` passes. The live value is the `project.max_cycles` column set by `vibey new --max-cycles` or `spec.maxCycles`. |
| `strict_loopback` | boolean | `false` | Accepted and currently without effect. Meant to tighten review-loopback routing ([ADR-0010](../architecture/decisions/0010-review-loopback-routing.md)); the REVIEW triage handler reads a `strict_loopback` job payload field that nothing sets, and never this key. |

```toml
[project]
name = "my-app"
repo = "~/src/my-app"
```

## `[isolation]` { #isolation }

Where BUILD and REVIEW sessions run. `vibey new` copies the table into the project's record and
the worker reads it there.

| Field | Type | Default | Notes |
|---|---|---|---|
| `level` | string | `"worktree"` | One of `worktree`, `container`, `vm`. |
| `allow_push` | boolean | `false` | Accepted and currently without effect. Meant to say whether a worktree may push to a remote. |
| `image` | string | `""` | The image every engine session runs in at `container` level. Required then, with no default: which tools a job needs is the project's call. It must hold the engine's binary. |
| `gate_image` | string | `""` | The image the egress gate runs in (needs `python3`). Required at `container` level. |
| `vm_template` | string | `""` | The Lima template a `vm` job boots from: a built-in name (`ubuntu-lts`, `template:debian`) or a local `.yaml` path. Required at `vm` level, no default; a URL, an option-like value or `..` is refused when the file is read. It must provide the engine's binary. |
| `vm_limactl` | string | `"limactl"` | The Lima command (a name on `PATH` or an absolute path). Declared, never searched for or installed. |
| `vm_cpus`, `vm_memory_gib`, `vm_disk_gib` | integer | `2`, `4`, `20` | Size of each job's VM (whole numbers of at least 1). |
| `egress` | array of strings | `[]` | Hosts a `container` or `vm` job may reach over HTTPS (port 443), and nothing else. Each element is a string; a bare host (`api.anthropic.com`) or `*.suffix` (every name below `suffix`, never `suffix` itself). An IP address, `*`, a wildcard on a top-level domain (`*.com`), a scheme, path, credential, comma or port is refused when the file is read. Empty means no network at all. |

```toml
[isolation]
level = "worktree"
allow_push = true
egress = ["github.com"]
```

The allow-list is enforced by the runner's egress gate (ADR-0083,
`src/vibey/infrastructure/gh/templates/runner/egress/egress_gate.py`), which reads the list as
`EGRESS_ALLOW`: a `CONNECT`-only HTTPS proxy that resolves each name itself and refuses one that
points at a non-public address. Start it with `EGRESS_MODEL_GATE=off` so a job is not also handed
the host's model server. `OciContainerExecutor` fails closed: a `ContainerConfig` whose network
is anything but `none` and has no `egress_proxy` (`host:port` of that gate) raises
`ContainerNetworkError`, as does an `egress_proxy` on `none`, `host` or `bridge`; the job gets
the gate's address as `HTTPS_PROXY` and an empty `NO_PROXY`. The network named must be an
`--internal` Docker network whose only other member is the gate. Vibey cannot check that from
the argv; `docker network inspect -f '{{.Internal}}'` says whether it is.

`worktree` isolation is the default and changes nothing: every job and phase runs in an
isolated ephemeral git worktree. `level = "container"` runs each **loop engine session** (the
BUILD and REVIEW processes `LoopProcessAdapter` starts) in a hardened container instead:
read-only root, all capabilities dropped, `no-new-privileges`, the worktree mounted at its own
path, no network but the egress gate, and the engine's allow-listed environment passed by name
(`-e NAME`) so a credential never appears in `ps`. The worker starts the gate on first use. This
is read off the project record, which `vibey new` copies from `[isolation]`, so it takes effect
for projects created with the table in their `vibey.toml`.

### `level = "vm"` { #isolation-vm }

Each loop-engine session runs in its own [Lima](https://lima-vm.io) virtual machine (QEMU or
Apple's Virtualization framework underneath: the same commands on macOS and Linux), named
`vibey-vm-<worker>-<run id>`, with its own kernel. vibey never installs or downloads a
hypervisor: the worker refuses to start a `vm` project when `vm_limactl` is not on `PATH`, saying so
in `vibey doctor` terms. What the guest gets:

- the worktree, mounted read-write at its own path, and **no other host file** (the instance's
  `mounts` are replaced, so Lima's default read-only `$HOME` mount is gone);
- no network but the egress gate: the same gate and the same `egress` list as `container`, run as a
  host process that the guest reaches at `host.lima.internal`. A first-boot `nftables` rule lets the
  session's user reach only loopback and that gate, and its `sudo` rights are removed so the rule
  cannot be lifted from inside; the user's DNS is refused even to loopback, and the guest's local
  resolver is stopped with an empty `resolv.conf`, since a stub resolver would forward queries
  upstream as another user. **Before the engine starts, four probes run in the
  guest** and the run does not start (the VM is destroyed) unless all hold: the gate answers, a
  direct connection to a public address is refused, a public name does not resolve, and the user
  cannot `sudo`;
- the engine's allow-listed environment forwarded by name (`LIMA_SHELLENV_ALLOW`), so no value is in
  a host argument list;
- a worktree `.git` file that is restored if the session rewrote it, but only once the VM is
  **confirmed deleted** (`limactl list` no longer names it). If that cannot be confirmed, the
  `.git` file is removed (host `git` then fails in that worktree rather than follow it), `stop`
  raises, and the run stays recorded for the worker's exit to retry; a guest that is still alive
  could write a new `.git`, which is why this only narrows the window. A session whose process fails to spawn has its VM removed at once. Lima mounts directories, not
  files, so unlike `container` it cannot be read-only; the host puts it back after the VM is gone.
  The git directory it points at is not mounted at all, so `git` does not work inside the guest.
  A full clone (a `.git` directory) is refused.

The host reads and writes the files in the worktree through the same symlink-refusing access as
`container`. Each worker's VMs and gate are removed on a clean exit or Ctrl-C. A worker killed
outright leaves instances whose names start with `vibey-vm-`: `limactl list` finds them, and
`VmEngineLauncher.reap_orphans()` removes every one that is not its own (do not call it while
another worker runs on the host).

**Not verified.** The suite exercises all of this against a fake `limactl`, the real egress gate on
loopback, and a real `sh -n` parse of the guest script. Nothing has been run against a real
hypervisor: the one test that boots a VM (`tests/infrastructure/vm/test_real_lima.py`) is skipped
unless `limactl` is installed and `VIBEY_VM_E2E=1`. The assumptions it would settle: the `--set`
expressions and `--tty=false` flags of the installed Lima version, `LIMA_SHELLENV_ALLOW` forwarding,
`host.lima.internal` resolving to the host's loopback, and the provision script running to
completion on the chosen template (it needs `nftables`, `getent`, `gpasswd` and `timeout`).

The host never follows a link inside the worktree at container level: the files it reads from and
writes into a worktree the session can write (events, meta, stop summary, snapshot, plan, inbox)
are opened one path component at a time without following symlinks, so a session cannot point
one at a host path. Each project's worker has its own internal network and gate, so two projects
with the same allow-list cannot reach each other's run containers. Gate commands (build.verify's
and build.integrate's) run in the same box as the sessions; only vibey's own `git diff HEAD` stays
on the host.

The runtime is `docker`, or `podman` when that is the only one on `PATH`. On a clean exit or
Ctrl-C the worker removes every run container it started, its own gate and the `--internal`
network it made. A worker that is killed outright cannot: everything it started carries the label
`vibey-owner=<its pid>`, and the next worker to start removes what belongs to a process that no
longer exists (a live worker's are never touched). `docker ps -a --filter label=vibey-owner` shows
what is there.

`vibey doctor` has an `isolation` section for this table. At `worktree` it says so. At `container`
it checks, against the real daemon, that the runtime answers, that both images are on this machine
(and names the `pull` that fixes a missing one), that the engine binary is on the job image's
`PATH`, that the gate comes up on an `--internal` network, and that a container on that network
cannot reach a public address; it removes everything it starts. A route out is a `FAIL`.

The sessions the project's phases start ask for the configured level (`[isolation] level`): BUILD
and REVIEW sessions, the gate commands, the DESIGN and decompose sessions and the engine's
`--version`/`doctor` probes (in a throwaway empty directory) all run in the job image at
`container`, and a session that asks for a level its process cannot give is refused, never run on
the host.

What it does **not** cover: vibey's own `git diff HEAD` still runs on the host, and at `vm` level
DESIGN, decompose and the probes do too (a VM needs a linked git worktree); an engine that authenticates from a file in `$HOME` (a CLI login) finds none in the container, so
give it an API key through `[engine_environment]`; and a hub address on the host's loopback is not
reachable from the job network. It needs a container runtime on the machine the worker runs on, so
it does not apply to a worker inside a Kubernetes pod (the Helm chart has no daemon): there the pod
is the boundary, and `vibey doctor` reports the runtime as not answering.

## `[budget]` { #budget }

The three `max_*` keys are parsed only. `ultra_no_cap` is a record that a command writes.

| Field | Type | Default | Notes |
|---|---|---|---|
| `max_dollars_per_cycle` | float or unset | unset (no cap) | Accepted and currently without effect. Intended per-cycle spend cap. Not validated. |
| `max_dollars_total` | float or unset | unset (no cap) | Accepted and currently without effect. Intended total spend cap across the project's lifetime. Not validated. |
| `max_turns_per_item` | integer or unset | unset (no cap) | Accepted and currently without effect. Intended per-work-item turn cap; the implemented cap (`max_cycle_turns`) is per cycle. Not validated. |
| `ultra_no_cap` | boolean | `false` | Written by `vibey budget no-cap` and `vibey budget cap` (into `./vibey.toml`, or the file `--toml` names) as the record of the no-cap declaration for ULTRA runs (ADR-0063). The command adds or changes this one line and leaves every other line of the file as it was. The worker reads the trusted `UltraNoCapChanged` ledger event, never this key: a `true` here with no event behind it declares nothing. |

```toml
[budget]
max_dollars_per_cycle = 15.0
max_dollars_total = 250.0
```

None of these keys is read at runtime. The live brake is the project's stored
`max_cycle_dollars` / `max_cycle_turns` (set by `vibey new --max-cycle-dollars`
/ `--max-cycle-turns` or the operator's `spec.maxCycleDollars` /
`spec.maxCycleTurns`, and changed afterwards by `vibey budget set` / `clear`; see
[Per-cycle caps](#per-cycle-caps-max_cycle_dollars-max_cycle_turns)).
`LedgerBudgetSource` reads the caps at every BUILD session and sums the spend
live from the current cycle's `TurnCompleted` and `BudgetSpent` ledger events,
never estimating it ahead of time. Tripping either cap parks a
`budget_exhausted` gate. With neither set, spend is uncapped.

`vibey cost` and `vibey budget` show those stored caps and that ledger sum. A
`budget` key in the stored project config is not read by either.

## `[verify]` { #verify }

**Accepted in `vibey.toml` and currently without effect.** The worker reads
`verify.require_independent_review` from the project's stored record
(`bootstrap._independent_review_required`, when `build_full_worker` builds the worker), but
`vibey new` does not copy `[verify]` into the record (`RUNTIME_CONFIG_KEYS` has no `verify`), and
the Kubernetes operator has no field for it. So no creation path sets it today, and every project
runs with the default.

| Field | Type | Default | Notes |
|---|---|---|---|
| `require_independent_review` | bool | `false` | When `true` in the record, `build.verify` always fails as `VIBEY` if the reviewing engine is the implementer, even when the configured pool has nobody else. When `false` (the default) a pool that cannot supply a second reviewer gets a self-review, recorded as a `DecisionRecorded` in the ledger so the weakened independence is visible. See [ADR-0035](../architecture/decisions/0035-independence-is-the-default-not-an-absolute.md). |

```toml
# Accepted, but vibey new does not copy it: this changes nothing today.
[verify]
require_independent_review = true
```

## `[measure]` { #measure }

Where measurements go and how often samplers run (sub-doctrine 8.g). `build_app` reads it from
`./vibey.toml`; each key can also be set by `VIBEY_MEASURE_<KEY>` in capitals, which wins over the
file and works with no file at all. The two lists are comma-separated there.

| Key | Default | Meaning |
|---|---|---|
| `fleet_project_id` | the fleet ledger's UUID | The ledger that holds measurements no one project owns. |
| `sample_seconds` | `60` | How often the worker's samplers run; a whole number, at least 1. |
| `family_telemetry` | `true` | Whether measurements also go to the family telemetry sink, after the ledger. |
| `family_spans` | `false` | Whether that sink records spans (needs `vibey-engine[azure]`). |
| `logs` | `[".vibey/measurements.jsonl"]` | Measurement logs `vibey measure ingest` reads, as written. |
| `amqp_queues` | `[]` | Extra RabbitMQ queues to sample, with the RabbitMQ job queue backend. |

## `[publish]` { #publish }

What happens to a finished project's work after REVIEW. Nothing leaves the machine unless
`mode` says so: the default finishes locally, as it always has. [The guide](../guides/publishing.md)
walks through it.

| Field | Type | Default | Notes |
|---|---|---|---|
| `mode` | `"off"`, `"interview"` or `"auto"` | `"off"` | `off` finishes locally. `interview` raises a `publish_interview` gate that shows exactly what would be pushed and where, and waits for you (or for a worker started with `--auto-publish`). `auto` publishes the proposal with no gate. |
| `visibility` | `"private"` or `"public"` | `"private"` | For a new GitHub repository. A public repository is always an explicit choice, here or in the interview. |
| `draft` | bool | `true` | Whether an opened pull request is a draft. |
| `base` | string | the remote's default branch, else `main` | The branch a pull request targets, or the branch a new repository's first push becomes. |
| `remote` | string | `"origin"` | The git remote to push to. |
| `owner` | string | the logged-in `gh` user | The user or organisation a new repository is created under. |

```toml
[publish]
mode = "interview"
visibility = "private"
draft = true
base = "develop"
remote = "origin"
owner = "my-org"
```

Names are checked: a `base`, `remote` or `owner` that could be read as a command-line option
(leading `-`) or holds a space or shell character is refused, as is an unknown key (`visibilty`),
and the project fails to start rather than publishing with a setting nobody meant. `vibey new`
copies the table from the project's file into its stored record, where the REVIEW phase reads
it; `vibey worker --auto-publish` answers the `publish_interview` gate for you.

## `[engines]` { #engines }

`enabled` and `weights` are parsed and validated, then never read: the pool a worker runs comes
from the local-engine switches and `vibey worker --engines`, and the round-robin weights from
the engine descriptors (`bootstrap/engine/services/bootstrap_support.py`). The dispatch keys are copied by `vibey new` and live.
`max_run_minutes` is read from the project's record, which `vibey new` never writes it to.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | array of strings | `["claudeloop"]`, plus every local engine whose switch is on | Accepted and currently without effect; still validated, so a retired or unknown engine here is refused. Must be a subset of the known engines below. `claudeloop`, the Claude Code CLI, is the default engine (sub-doctrine 8.b, `DEFAULT_ENGINES`, ADR-0107). No local engine is on without declaration (`LOCAL_ENGINES_ON_BY_DEFAULT` is empty). If the list is omitted, each switched-on local engine (`gptossloop`, `qwenloop`) is appended too. `claudeloop-local` is paid-side and never appended: name it here to declare it (ADR-0137). A local engine named here while its switch is off is refused. |
| `max_run_minutes` | positive integer | `240` | The wall-clock limit on one BUILD engine session (`build.implement` or `build.verify`). Past it the session is stopped and the job fails as `ENGINE`: three in a row open that engine's circuit so the retry rotates away, and the job's bounded attempts still end in a park, never a loop. A hung session used to keep its job's lease alive forever. There is no "off": a value that is not a positive whole number is ignored. Read by the worker from the project's stored config, into which `vibey new` copies only `[engines]`'s [dispatch keys](#engine-dispatch), so in `vibey.toml` it is accepted and currently without effect: set it with `VIBEY_ENGINE_MAX_RUN_MINUTES`. `parse_config` does not check this key. |
| `weights` | table of string→int | `{}` | Accepted and currently without effect. Meant as the per-engine weight for smooth weighted round robin ([ADR-0005](../architecture/decisions/0005-smooth-weighted-round-robin.md)). Keys must be known engines; values are not validated. |
| `mode` | `"singleton"`, `"hybrid"` or `"auto"` | `"auto"` | How BUILD jobs are dispatched across the tiers ([hybrid engine dispatch](#engine-dispatch), [ADR-0079](../architecture/decisions/0079-hybrid-engine-dispatch.md)). `VIBEY_ENGINES_MODE` overrides it. |
| `overflow_after_seconds` | integer ≥ 0 | `600` | How long a BUILD job must have been held for a local slot before a paid engine may take it as overflow. `VIBEY_ENGINES_OVERFLOW_AFTER_SECONDS` overrides it. |
| `paid_daily_cap` | integer ≥ 0 | `10` | The most paid overflows one project may take per UTC day, counted from the ledger. `0` means no overflow; there is no value that means "uncapped" (sub-doctrine 8.b). `VIBEY_ENGINES_PAID_DAILY_CAP` overrides it. |
| `slot_poll_seconds` | integer ≥ 1 | `30` | How soon a job held for a local slot is looked at again (never later than its remaining wait). |
| `auto_window_hours` | integer ≥ 1 | `168` | How much of the project's BUILD history `auto` measures. |
| `auto_min_sessions` | integer ≥ 1 | `20` | Fewer local sessions than this in the window and `auto` chooses `singleton`. |
| `auto_min_contention` | number 0–1 | `0.25` | The share of local sessions that must have found every local slot occupied before `auto` may choose `hybrid`. |
| `auto_max_age_hours` | integer ≥ 1 | `24` | How long a recorded measurement decides before it is taken again. |

```toml
[engines]
enabled = ["claudeloop", "codexloop"]
max_run_minutes = 120
mode = "hybrid"
paid_daily_cap = 5

[engines.weights]
claudeloop = 3
codexloop = 1
```

Known engine ids: `claudeloop`, `codexloop`,
`gptossloop` (valid in `enabled` and `[phases.*].engines` only once `features.gptossloop = true`), `qwenloop` (valid in
`enabled` and `[phases.*].engines` only once `features.qwenloop = true`), and
`claudeloop-local` (paid-side, no switch: naming it declares it, ADR-0137). `opencode` is no
longer an engine: its engine and runner were deleted, and a `vibey.toml` that names
it is refused as an unknown engine. `cursorloop` and `agyloop` were retired by
ADR-0078: a `vibey.toml` that names either — in `[engines]`, `[phases.*].engines` or
`[engine_environment]` — is refused with an error that names the ADR.

`paidloop` may be written where one of these ids goes — in `enabled`, `weights`,
`[phases.*].engines` or `--engines` — and declares paidloop with `claudeloop` alone.
Name another paid adapter to add it. A weight for both `paidloop` and `claudeloop`
is refused. `sovereignloop` is not accepted this way.

### `invocation`: local processes or loop services { #engine-invocation }

`[engines] invocation` (`VIBEY_ENGINE_INVOCATION`) is `subprocess`, the default, or `service`,
which reaches the same engine pool through the two [loop services](cli.md#vibey-loop-service)
over the message bus (`VIBEY_BUS_AMQP_URL`). Rotation, [failover](#failover), [hybrid
dispatch](#engine-dispatch), login rechecks and the `EngineSelected` record work the same in
both.

A run request sets no environment ([ADR-0139](../architecture/decisions/0139-a-run-request-names-a-profile-the-loop-service-declares.md)).
A project that declares `isolation.level` other than `worktree`, or `engine_environment`, must
also name a [loop service profile](#loop-profiles) that declares the same, or the worker refuses
to start. A BUILD session holding a web grant passes the path of its token file, and the loop
service supplies the hub's address. `[test_harness] route_engines` is read by the **loop service**,
from its own `vibey.toml` and environment. Set it there.

Service mode is not the default. In it, the loop services an install needs are `paidloop`, with one
seat for each paid engine in `[engines] enabled`, when there is one, and `sovereignloop` when a
local engine is switched on or there is no paid seat. [`vibey up`](cli.md#vibey-up) starts them,
[`vibey supervisor install`](cli.md#vibey-supervisor) and `vibey acp` keep them running, and all
three need `VIBEY_BUS_AMQP_URL`. A paid engine that `[loop_services.paidloop] models` does not
declare has no seat, and `vibey up` says so.

#### `[loop_services]` { #loop-services }

What each loop service runs. The service reads it from the `vibey.toml` of the folder it starts
in; there are exactly two loops, `sovereignloop` and `paidloop`, and an unknown key is refused.

| Key | Default | Meaning |
|---|---|---|
| `root` | `/` | An absolute path; a run whose working directory is outside it is refused. |
| `state_dir` | the platform state folder + `loop_services/<loop>` | Where a loop keeps routes, cursors and measurements. Absolute, or empty. |
| `profiles.<name>` | none | [Named isolation and environment profiles](#loop-profiles). |

Under `[loop_services.sovereignloop]` and `[loop_services.paidloop]`:

| Key | Default | Meaning |
|---|---|---|
| `models` | the loop's one default | Its seats: model names for `sovereignloop`, paid engine ids (`claudeloop`, `codexloop`) for `paidloop`. |
| `default_model` | the sovereign default model | `sovereignloop` only. Must be one of `models` when those are named. |
| `model_context` | `131072` for the two `gpt-oss` defaults, else `32768` | `sovereignloop` only: table of model to context window. |
| `seats.<name>.prefetch` | the loop's `capacity` | 1 to 64. |
| `capacity` | `1` | 1 to 64. Raise this for throughput; `replicas` is refused (sub-doctrine 8.c). |
| `router_prefetch` | `16` | 1 to 1000. |
| `delivery_limit` | `3` | 1 to 1000. |
| `consumer_timeout_seconds` | `21600` | At least 60. |
| `residency_max_wait_seconds` | `900` | At least 0. |
| `residency_min_hold_runs` | `1` | At least 0. |
| `unload_on_switch` | `true` | Boolean. |
| `schedule_interval_seconds` | `5` | Above 0. |
| `route_wait_seconds` | `30` | At least 1. |
| `run_queue_wait_seconds` | `3600` | At least 1. |
| `run_deadline_seconds` | `21600` | At least 1. |
| `supersede_grace_seconds` | `30` | At least 1. |
| `stale_lock_seconds` | `300` | At least 0. |
| `probe_timeout_seconds` | `10` | At least 1. |
| `doctor_probe_timeout_seconds` | `120` | At least 1. |
| `publish_progress` | `true` | Boolean. |

#### Loop service profiles { #loop-profiles }

The loop service declares each profile in its own `vibey.toml`, with tables shaped like
[`[isolation]`](#isolation) and [`[engine_environment]`](#engine_environment):

```toml
[loop_services.profiles.boxed.isolation]
level = "container"
image = "registry.example/engine:1"
gate_image = "registry.example/egress-gate:1"

[loop_services.profiles.boxed.engine_environment]
allow = ["MY_PROJECT_KEY"]
```

The project names it, and declares the same two tables as it would without a loop service:

```toml
[loop_profile]
name = "boxed"
```

| Key | Type | Default | Notes |
|---|---|---|---|
| `[loop_profile] name` | string | unset | Copied by `vibey new`. Used only in service mode. |
| `[loop_services.profiles.<name>] isolation` | table | `worktree` | As `[isolation]`. |
| `[loop_services.profiles.<name>] engine_environment` | table | the defaults | As `[engine_environment]`. |

The loop service refuses a run that names a profile it does not declare, or whose two tables differ
from the project's. A `VibeyProject` resource cannot name a profile yet.

### `[engines.slots]` { #enginesslots }

Copied by `vibey new` with the other dispatch keys, and read by the worker under `hybrid`.

| Field | Type | Default | Notes |
|---|---|---|---|
| *engine id* | integer ≥ 1 | `1` for a local engine, `2` for a paid one | The engine's concurrent slots under `hybrid`: how many leased BUILD jobs it may hold at once. Keys must be known engines. One is what a default Ollama serves; declare more where the host measured it can carry them (sub-doctrine 8.j). |

### `[engines.evidence]` { #enginesevidence }

The limits within which measured evidence may move rotation weights (sub-doctrine 8.g). Engine
selection reads each engine's recent measured runs, scales its weight by a factor inside these
limits, and records each change on the ledger. It is read from `./vibey.toml` by `build_app`; each
key has an environment override, `VIBEY_ENGINES_EVIDENCE_<KEY>`, which beats the file.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | boolean | `true` | Whether evidence may move weights. |
| `floor` | number above 0, at most 1 | `0.5` | The smallest factor. |
| `ceiling` | number at least 1 | `1.5` | The largest factor. |
| `min_samples` | integer ≥ 1 | `20` | Fewer measured runs than this leave the factor at 1. |
| `success_share` | number 0–1 | `0.5` | How much of the factor is success rate; the rest is latency. |
| `window` | integer 1–1000 | `50` | The most recent measured runs per engine that are read. |

### Hybrid engine dispatch { #engine-dispatch }

Sub-doctrine 8.a makes the local tier the preference, and under `singleton` that is all
selection knows: any local engine that can take a job gets it, however many jobs it is
already running, and BUILD queues behind the one local model slot. `hybrid` adds one
narrow path, sub-doctrine 8.k's **overflow**
([ADR-0079](../architecture/decisions/0079-hybrid-engine-dispatch.md)):

1. A local engine with a free slot always takes the job.
2. When every eligible local slot is occupied and a paid engine with a free slot exists
   and the cap allows one, a job that has waited less than `overflow_after_seconds` is
   **held** in the queue (a capacity defer: no attempt is spent) and looked at again
   after `slot_poll_seconds`. Its first hold on each attempt is an `EngineSlotWaitStarted`
   ledger event.
3. Once it has waited long enough, a paid engine takes it as **overflow**, reserved against
   `paid_daily_cap` under the project row's lock and recorded as an
   `EngineOverflowSelected` event naming the occupied slots, the wait and what is left of
   the cap.
4. When overflow cannot happen — no paid engine free, or the cap reached — the job is
   assigned to local and waits there, exactly as under `singleton`.

Slots in use are the queue's unexpired leases with an assigned engine, across every
project. `auto` (the default) chooses `hybrid` only from an `EngineDispatchMeasured`
event: over the last `auto_window_hours`, at least `auto_min_sessions` local BUILD
sessions, at least `auto_min_contention` of them begun with every local slot occupied,
and a median wait for a slot of at least `overflow_after_seconds`. A measurement for
other engines, slots, thresholds or vibey version, or older than `auto_max_age_hours`, is
taken again; one that cannot be taken means `singleton`. `vibey ledger` shows every
measurement, hold and overflow.

The worker reads these keys from the project's stored config: `vibey new` copies
`[engines]`'s dispatch keys (and only those) from `vibey.toml`, and the
`VIBEY_ENGINES_*` variables overlay them.

### `[engines.claudeloop_local]` { #enginesclaudeloop_local }

Which claudeloop backend profile the `claudeloop-local` engine runs, and what vibey
may claim about it ([ADR-0038](../architecture/decisions/0038-local-engines-are-preferred-first.md),
`ClaudeloopLocalConfig`). The engine is paid-side and joins only when the project declares it in
[`[engines].enabled`](#engines) ([ADR-0137](../architecture/decisions/0137-claudeloop-local-is-a-declared-only-paidloop-adapter.md)); this table only describes it.

| Field | Type | Default | Notes |
|---|---|---|---|
| `profile` | string | `"local"` | Names a `[profiles.NAME]` table in claudeloop's own config; that profile, not vibey, carries the local server's `base_url` and the model tiers. Must not be empty. `VIBEY_CLAUDELOOP_LOCAL_PROFILE`, when set and non-empty, overrides it. |
| `context_window` | integer | `32768` | The engine descriptor's context window. Must be a positive integer. Keep it equal to the profile's own `context_window` and the server's `OLLAMA_CONTEXT_LENGTH`. |
| `structured_verdict` | boolean | `false` | Claims the structured-verdict capability. A local model earns it only when `vibey doctor --conformance` proves it for the model the profile configures; a claim conformance cannot prove makes the engine ineligible rather than trusted. |

`vibey doctor` and `vibey loops` read this table from `./vibey.toml`, as they read
`[features]`; a malformed table makes `vibey loops` exit 3. The worker reads it from
the project's stored config, which no creation path writes today (`vibey new` copies
only the tables listed [above](#what-is-read-at-runtime-today), and the Kubernetes
operator stores `engines` as a flat list, which is read as "not configured"), so a
worker runs `claudeloop-local` on these defaults unless `VIBEY_CLAUDELOOP_LOCAL_PROFILE`
names another profile. The [local models guide](../guides/local-models-ollama.md) shows
a working profile.

## `[test_harness]` { #test_harness }

The machine's one test run at a time (sub-doctrine 8.e,
[ADR-0140](../architecture/decisions/0140-the-test-harness-runs-once-per-machine-and-answers-a-repeat-from-its-record.md)).
The commands are under [`vibey test run`](cli.md#vibey-test-run). Where a variable is named it
beats the file, and the file beats the default. Every key has a default, so no `vibey.toml` is
needed.

`vibey test` and `vibey test-harness` read `./vibey.toml`, or `--config`; the pytest plugin in
`queue` mode reads the `vibey.toml` at pytest's root directory. In `locked` mode the plugin reads
the environment and the defaults only. A file read here is parsed whole, so it needs
`[project] name`.

| Key | Type | Default | Environment | Meaning and limits |
|---|---|---|---|---|
| `backend` | string | `auto` | `VIBEY_HARNESS_BACKEND` | `auto`, `local` or `rabbitmq`. `auto` uses the queue when a [`[bus]`](#bus-sovereign-default-rabbitmq) URL is configured and a harness service consumes the queue, and otherwise says why it runs locally. `rabbitmq` with no URL fails ([E0120](errors.md#e0120)). |
| `state_dir` | path | `$XDG_STATE_HOME/vibey/test-harness`, else `~/.local/state/vibey/test-harness` | `VIBEY_HARNESS_STATE_DIR` | Holds the machine's lock, records, logs and dead letters. Starts with `/` or `~`. One directory is one "machine": share it between users that share a host. |
| `root` | path | `/` | `VIBEY_HARNESS_ROOT` | A requested directory outside it is refused. Narrow it where others can publish to the broker. |
| `instance` | string | the host name, sanitized | `VIBEY_HARNESS_INSTANCE` | Names the machine's queue. `[a-z0-9][a-z0-9-]{0,62}`. |
| `command` | array of strings | `["uv", "run", "--no-sync", "pytest"]` | -- | The test command. A request naming another one is refused. |
| `coverage_command` | array of strings | `["uv", "run", "--no-sync", "coverage"]` | -- | Checks the `--gate` floors. |
| `base_env` | array of names or `PREFIX*` | `PATH`, `HOME`, `USER`, `LOGNAME`, `LANG`, `LC_*`, `TMPDIR`, `TZ`, `SHELL`, `TERM`, `XDG_*`, `UV_*` | -- | Variables a run takes from the instance. |
| `pass_env` | array of names or `PREFIX*` | `VIBEY_TEST_*`, `VIBEY_QUEUE_BACKEND`, `VIBEY_ENGINE_INVOCATION`, `PYTEST_ADDOPTS`, `VIBEY_SHARD`, `CI` | -- | Variables a run takes from the requester; their digests are part of its key. No `VIBEY_HARNESS_*` name. |
| `database_env` | string | `VIBEY_TEST_DATABASE_URL` | -- | The variable holding the test database's DSN; its server version is part of the key. `""` turns the probe off. |
| `tree_exclude` | array of relative paths | `[".hypothesis/"]` | -- | Paths left out of the working-tree digest. |
| `pass_ttl_seconds` | integer ≥ 0 | `86400` | -- | How long a pass answers a repeat. |
| `fail_ttl_seconds` | integer ≥ 0 | `900` | -- | How long a failure answers a repeat. |
| `run_bound_seconds` | integer ≥ 60 | `3600` | -- | A longer run is killed and dead-lettered. |
| `queue_wait_seconds` | integer ≥ 1 | `3600` | -- | A run that has not started by then is answered `saturated` (exit 75). |
| `wait_seconds` | integer ≥ 1 | `7200` | `VIBEY_HARNESS_WAIT_SECONDS` | How long the requester waits; the run goes on (exit 75). Also the lock wait in `locked` mode. |
| `output_tail_bytes` | integer 1024–10485760 | `65536` | -- | How much output an answer carries. |
| `retention_days` | integer ≥ 1 | `14` | -- | Age at which records are pruned. Unanswered dead letters are kept. |
| `delivery_limit` | integer 1–100 | `3` | -- | Deliveries before the broker dead-letters a request. |
| `reconcile_interval_seconds` | integer ≥ 1 | `30` | -- | How often the service drains its dead-letter queue. |
| `route_engines` | string | `queue` | -- | `off`, `locked` or `queue`: how an engine session's `pytest` is routed. In [service mode](#engine-invocation) the loop service's own value applies. |
| `engine_wait_seconds` | integer ≥ 1 | `110` | -- | The wait an engine session is given, kept below its shell's time limit. |

```toml
[test_harness]
backend = "local"
root = "~/git"
fail_ttl_seconds = 300
```

Set per invocation, not in the file:

- `VIBEY_HARNESS_ROUTE` (`off`, `locked`, `queue`) overrides pytest's `vibey_harness_route` ini
  key, which defaults to `off`. The ini key is pytest configuration, not `vibey.toml`.
- `VIBEY_HARNESS_FRESH=1` runs again even if a result is on record.
- `VIBEY_HARNESS_RUN` is set by the harness inside a run so that nested pytest runs directly. Do
  not set it yourself.

## `[phases.design]`, `[phases.build]`, `[phases.review]` { #phases }

One key has an effect: `[phases.build] parallelism`. Every other key here is parsed only. Each
phase table accepts the same three fields:

| Field | Type | Default (per phase) | Notes |
|---|---|---|---|
| `effort` | string | `design` = `high`, `build` = `low`, `review` = `high` | One of `trivial`, `low`, `standard`, `high`, `max`. |
| `engines` | array of strings or unset | unset (falls back to `[engines].enabled`) | Engine ids this phase may use. Not validated against known engines or `[engines].enabled`, and not checked to be a list; only a retired engine id is refused (see above). |
| `parallelism` | integer or unset | unset | In `[phases.build]`: the most lanes `vibey worker --parallelism` runs for this project, in place of the default of two per engine; never more than the CPUs. A whole number, at least 1. `vibey new` copies it, and `vibey config refresh PROJECT_ID --table phases --yes` updates it. A worker started with `--all-projects` does not read it. Elsewhere: no effect. |

```toml
[phases.build]
effort = "standard"
engines = ["claudeloop", "codexloop"]
parallelism = 4
```

## `[design.interview]` { #designinterview }

How the DESIGN interview declares each question's default. `vibey new` copies the
`[design]` table into the project record, and the `design.interview` handler reads it
from there (`DesignConfig.from_data`) every time it records a question batch.

| Field | Type | Default | Notes |
|---|---|---|---|
| `default_scope` | `"narrowest"` or `"model"` | `"narrowest"` | Whose appetite a declared default follows. Any other value is refused by `vibey new`; a malformed value in a stored record fails the interview job rather than reading as `narrowest`. `vibey new --design-default-scope` overrides the file. |

A default is what `vibey answer ID --defaults` takes, and what an unanswered
non-blocking question becomes as an assumption. When the model writes both a question
and its default, accepting defaults accepts the model's appetite: live on issue #998,
a pure README insertion answered "Yes" to "Should we add a unit test ... / commit the
generation script / run it in the existing CI pipeline?" and grew a CI change that the
delegated approver may never approve.

- **`narrowest`** — a yes/no question (it opens with *should*, *do*, *will*, *is* ...)
  that proposes to *add, also, include, extend, enforce, automate, introduce, create,
  commit, integrate, provide* or run something *as part of* another thing, and names an
  artefact the intake does not name — a test, CI, pipeline, workflow, script, hook,
  lint, check, comment, badge, changelog, generator, tool, automation, configuration,
  dependency or Makefile target — has an affirmative default rewritten to
  `No (the intake does not ask for this; out of scope)`. A default that already declines
  is left alone, and so is every question that proposes no new artefact: *"Should the
  anchor generation follow GitHub's algorithm exactly?"* is about how to do what was
  asked, and *"Do we need to include sub-headings?"* is about the granularity of the
  requested table of contents, not a new thing beside it. The intake is the issue text
  that seeded the ledger (`vibey new --intake`). Both providers are also asked, in their
  prompt, for the narrowest default at source (`QUESTION_DEFAULT_CONTRACT`); the rewrite
  is the deterministic half, since a model can ignore prose.
- **`model`** — the model's default is recorded as the model wrote it.

A rewritten default is recorded, never silent: the `QuestionAsked` payload carries the
narrowed `default`, the model's own as `model_default`, and a one-sentence
`default_reason` naming the artefacts beyond the intake; the gate prompt shows
`[default: No (...); narrowed from the model's 'Yes']`. A person who answers a question
explicitly is never overridden. The triaged-delivery bridge creates every project with
`--design-default-scope narrowest`, whatever the repository declares: accepting defaults
unattended is bounded only under it.

```toml
[design.interview]
default_scope = "narrowest"
```

## `[provision]` { #provision }

Parsed only.

| Field | Type | Default | Notes |
|---|---|---|---|
| `plugins` | array of strings | `[]` | Accepted and currently without effect. Reserved for agent-surface provisioning plugins ([ADR-0011](../architecture/decisions/0011-agent-surface-provisioning.md)); `infrastructure/engine/services/agent_surface_provisioner.py` does not read it today. |

```toml
[provision]
plugins = []
```

## `[deploy]` { #deploy }

Which cloud a deployment targets. `vibey new` copies the table into the project's record, where
the deployment handlers and the worker read `target` and `iac`. A project enters
the deployment stage set (DEPLOY_DESIGN, DEPLOY_EXECUTE, DEPLOY_REVIEW) when someone answers
REVIEW's deployment `choice` gate with `deploy`; declining it, or the gate's default
`local_only`, finishes the project locally. With `skip = true` nobody is asked.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | boolean | `false` | Accepted and currently without effect: the opt-in is REVIEW's gate. |
| `skip` | boolean | `false` | Finish locally after REVIEW without raising that gate. The ledger records `DeploymentDeclined` with `source: deploy.skip`. It can only decline. `vibey new --no-deploy` sets it for one project, and [`vibey config refresh --table deploy`](cli.md#vibey-config) copies it into an existing one. A gate already open is still yours to answer. To deploy a finished project after all, run [`vibey deploy start`](cli.md#vibey-deploy), which removes the setting. |
| `target` | string | `"openstack"` | `"openstack"` or `"azure"`, the targets with an adapter, or `"paid"` for sub-doctrine 8.b's default paid cloud (Azure until the AWS adapter exists); any other value is refused. The default is the sovereign cloud (sub-doctrine 8.b). The synthesized deployment spec takes its provider and default region (`RegionOne`, `eastus`) from it. Deployment is simulated unless the worker runs with `--cloud cli`, and it ships a stock image, not your project's. |
| `iac` | string | the target's first format | `openstack` runs `"heat"`; `azure` runs `"bicep"` (default) or `"arm"`. A format the target does not run is refused. The synthesized spec uses it unless an interview answer names another. |

```toml
[deploy]
enabled = true
target = "openstack"
iac = "heat"
```

## `[ledger]` { #ledger }

Whether a project's ledger is copied into sealed, compressed segments as it ages
([ADR-0123](../architecture/decisions/0123-the-ledger-rotates-through-its-tiers-by-copy-first-and-a-guarded-retire-after-a-ruling.md),
stage one). **Nothing is removed:** every row stays in the `event` table, so rotation uses
more disk, not less. It is off until `standard_n` is declared.

```toml
[ledger]
standard_n = 100000
```

| Key | Type | Default | Meaning |
|---|---|---|---|
| `standard_n` | whole number >= 1 | unset (rotation off) | The newest records that are not sealed yet. No default is chosen for you. |
| `segment_records` | whole number >= 64 | `1024` | Records in one segment. |
| `codec` | string | `"jsonl+zlib"` | The segment format. Only this one exists. |
| `archive_bucket` | string | `"vibey-ledger"` | The bucket `vibey ledger archive` writes on the blob surface. |

An unknown key is refused. While a worker is idle it queues a `ledger.rotate` job for the
next whole segment older than the newest `standard_n` records, one per project per sweep
(the sweep interval is the gate reminders'). The job seals the segment, reads it back to
verify it, and appends a `LedgerSegmentSealed` event with the bytes in and out, the ratio,
the duration and the record count. A replayed job stores and records nothing twice.

`vibey ledger archive` copies the sealed segments to the blob surface
([CLI reference](cli.md#vibey-ledger)). Per project the bucket holds `<project>/data/<sha256>`
(a segment's stored bytes), `<project>/segments/<first seq>.json` (its range, codec, digest and
manifest) and `<project>/head.json` (how far the entries reach, so a lost entry is not taken
for the end). Data and entries are written once, read back, and never replaced.

## `[notifications]` { #notifications }

Notifications are opt-in because outbound webhooks, messages, email and SMS are
side effects, and no channel reaches a person with zero configuration: a webhook
needs a public destination and the other channels need a host-side connector.
So `enabled` stays `false` by default. There is no OS desktop channel: it was
retired when ACP became the primary interface, so a gate or a phase change
surfaces in the ACP chat and in `vibey gates`. A `desktop` key left in an older
`vibey.toml` or stored project config is read and ignored, never an error. `vibey new`
copies this table into the project's stored config; `build_app()` constructs
one service and applies the project policy when a worker raises a gate or a
project changes phase.

**Whether anyone was told is recorded, never assumed.** Every notice about a
gate -- notice `0` when it is raised, reminder `1`, `2`, ... while it waits --
ends in exactly one ledger event: `GateNotified` when at least one channel took
it (with what each channel reported), or `GateNoticeUndeliverable` with the
reason -- `disabled`, `no_channel` (enabled with no webhook, messaging, email or SMS channel),
`config_invalid`, `unwired` (a process composed without a sink) or `failed` --
and a `gate.notice_undeliverable` warning. A project nobody can hear is said
once per gate, at its raise notice, and not reminded about. One event per gate
and notice number, fleet-wide: a replayed sweep records nothing. Both kinds are
withheld from ledger publication.

**A gate still waiting is reminded about.** An idle `vibey worker` sweeps its
project's open gates at most every `sweep_interval_seconds`; `vibey gates
--remind` runs the same sweep on demand, so a supervisor can schedule it where
no worker idles ([CLI reference](cli.md#vibey-gates-project_id)). A gate with no raise
notice on record -- one raised by the queue reaper, for instance -- gets
one; a gate open `remind_after_seconds` after it was raised gets a reminder
every `remind_every_seconds`, at most `max_reminders` times. A sweep that was
down sends the one reminder now due, not every one it missed. `vibey doctor`
reports how many open gates are in projects nobody will be told about
(`WARN gate-notices ... gates waiting, nobody will be told`).

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | boolean | `false` | Enables delivery for this project. |
| `webhooks` | array of tables | `[]` | Each table requires `url` and may include a `secret`; URLs must be public `http://` or `https://` destinations at publish time (loopback, private, link-local, reserved, local-name, credential-bearing, and redirecting endpoints are rejected). Secrets sign the JSON payload with `X-Vibey-Signature: sha256=...`. The payload names the gate, its kind, its job and the `notice` number -- never the gate's prompt. |
| `messaging` | boolean | `true` | Sends the notice to the [`[messaging]`](#messaging) room, when the host has one. `false` leaves that channel off for this project. |
| `email_to` | array of strings | `[]` | Addresses the notice is emailed to through the Email surface. Blank entries are dropped. |
| `sms_to` | array of strings | `[]` | Numbers the notice is texted to through the SMS surface. Blank entries are dropped. |
| `remind_after_seconds` | int ≥ 1 | `86400` | How long a gate waits before its first reminder: a day. |
| `remind_every_seconds` | int ≥ 1 | `86400` | The time between reminders after the first. |
| `max_reminders` | int ≥ 0 | `7` | The most reminders one gate gets -- a week of daily ones at the defaults. `0`: none; the raise notice is still sent and recorded. |
| `sweep_interval_seconds` | int ≥ 1 | `300` | How often an idle worker looks for due reminders. Read from `./vibey.toml` by `build_app`, like [`[queue.reap]`](#queuereap), since the sweep is the process's; the other keys are read from each project's stored config. |

```toml
[notifications]
enabled = true
messaging = true
remind_after_seconds = 43200   # first reminder after 12 hours
max_reminders = 4

[[notifications.webhooks]]
url = "https://ops.example/vibey"
secret = "replace-me"
```

## `[telemetry]` { #telemetry }

`build_app()` constructs the in-process tracer and metrics recorder. Workers
record job spans, queue latency, phase duration, engine selections, engine
turns, handoff-gate failures, and cost spend; the queue, gate and ledger
repositories add job transitions, expired leases reclaimed, queue depth by
state, gates raised and answered, and ledger appends. The recorder is available to
the running application, and with [`[telemetry.otlp]`](#telemetry-otlp) switched on the same
spans and metrics are also exported over OTLP to a collector.

The keys are read from two places. `enabled` is copied by `vibey new` into the project's record
and read per project. `max_spans` and `max_samples` size the process's buffers, so `build_app`
reads them once per process, from `./vibey.toml` or the environment.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | boolean | `true` | Set `false` to disable runtime tracing and metrics for this project. Read from the project's record. |
| `export_path` | string or unset | unset | Accepted and currently without effect: reserved for a future file or exporter integration. It is validated and stored. |
| `max_spans` | integer | `10000` | How many finished spans the in-process tracer keeps. Only the newest are kept; the oldest are dropped first. Must be at least 1. Read from `./vibey.toml` by `build_app`; `VIBEY_TELEMETRY_MAX_SPANS` overrides it. |
| `max_samples` | integer | `1000` | How many latency or duration samples the metrics recorder keeps per series (queue latency per job kind, phase duration per phase). Only the newest are kept. Must be at least 1. Counters (engine selections, handoff-gate failures, cost spend) are not capped. Read from `./vibey.toml` by `build_app`; `VIBEY_TELEMETRY_MAX_SAMPLES` overrides it. |

```toml
[telemetry]
enabled = true
export_path = "~/.local/state/vibey/telemetry.jsonl"
max_spans = 10000
max_samples = 1000
```

### `[telemetry.otlp]` { #telemetry-otlp }

The OpenTelemetry (OTLP) exporter. **Off by default**: with the table absent or `enabled = false`
nothing is built, no OpenTelemetry package is imported, and no data leaves the process. It is
also off for a project whose `[telemetry] enabled` is `false`.

**Set it in your own `vibey.toml`** (in your configuration folder, `~/Library/Application
Support/vibey` on macOS, `$XDG_CONFIG_HOME/vibey` elsewhere), never in a project's. Where
telemetry goes, and which variable's value is sent with it, decide where a credential ends up, so
a checkout's `vibey.toml` is not heard on this table: vibey ignores it there and logs a warning
that says so (ADR-0101, the rule `[web]` and `[hub]` follow). A project's file can still turn
telemetry off with `[telemetry] enabled = false`.

Switching it on needs the exporter packages, which are an extra:
`pip install 'vibey-engine[otlp]'`. If they are missing, or a header is malformed, vibey logs one
warning and carries on with the in-process record alone: telemetry is a side channel and never
stops a worker. A collector that is down is handled the same way, with one warning per failing
hook.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | boolean | `false` | Switches the exporter on. |
| `endpoint` | string or unset | unset | The collector's **base** URL, `http://` or `https://`, never with credentials in it. For `http/protobuf`, `/v1/traces` and `/v1/metrics` are appended. For `grpc` it is used as given, and plain `http://` means an unencrypted channel. Unset leaves the choice to the SDK: `OTEL_EXPORTER_OTLP_ENDPOINT`, else the protocol's localhost default. |
| `protocol` | string | `"http/protobuf"` | `"http/protobuf"` or `"grpc"`. |
| `headers_env` | string | `"OTEL_EXPORTER_OTLP_HEADERS"` | The **name** of the environment variable that holds the request headers, as `name=value,name2=value2` (values percent-decoded). It must be an OpenTelemetry headers variable (`OTEL_…HEADERS`): no other variable can be named. There is deliberately no key for the headers themselves: a header is usually a bearer token. A `headers = ...` key is refused. Headers are not sent over plain `http://` to a host other than `localhost`, `127.0.0.1` or `::1`; use `https://`. |
| `service_name` | string | `"vibey"` | The `service.name` resource attribute. Must not be empty. |
| `metric_interval_seconds` | integer | `60` | How often metrics are pushed. At least 1. |
| `timeout_seconds` | integer | `10` | The bound on each export request. At least 1. |

What is exported, under the instrumentation scope `vibey`:

| Signal | Name | Attributes |
|---|---|---|
| Span | `job:<kind>`, with child spans `turn` and `handoff` | `project_id`, `cycle`, `phase`, `job_kind`, `engine_id`, `effort` |
| Counter | `vibey.engine.selections` | `project_id`, `engine_id` |
| Histogram (s) | `vibey.queue.latency` | `project_id`, `phase`, `job_kind` |
| Histogram (s) | `vibey.phase.duration` | `project_id`, `phase` |
| Counter | `vibey.handoff.gate_failures` | `project_id`, `rule_id` |
| Counter (USD) | `vibey.cost.spend` | `project_id`, `engine_id`, `phase` |
| Counter | `vibey.queue.jobs` | `project_id`, `transition`: `enqueued` (every enqueue call, an idempotent replay included), `claimed`, `acked`, `nacked`, `parked`, `deferred` |
| Counter | `vibey.queue.leases_reaped` | none |
| Gauge | `vibey.queue.depth` | `project_id`, `state`; the latest reading, taken whenever the depth is read |
| Counter | `vibey.gates` | `project_id`, `kind`, `outcome`: `raised`, `answered`, `replayed` |
| Counter | `vibey.ledger.appends` | `project_id`, `kind` |
| Histogram (s) | `vibey.ledger.append.duration` | `project_id`, `kind` |

An exception's text (`error.message`) is never exported; a failed span carries the exception's type
only. Not exported yet: per-tool-invocation spans, and the media-provider metrics (there is no media
provider to measure). The exporter uses its own SDK providers and does not touch the global
OpenTelemetry providers, so it coexists with the Application Insights path of
`vibey-engine[azure]`.

```toml
# In your own vibey.toml, not a project's.
[telemetry.otlp]
enabled = true
endpoint = "https://collector.internal.example:4318"
protocol = "http/protobuf"
# The token itself is never written here. Export it where the worker runs:
#   export OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer ..."
headers_env = "OTEL_EXPORTER_OTLP_HEADERS"
service_name = "vibey"
metric_interval_seconds = 60
timeout_seconds = 10
```

## `[features]` { #features }

| Field | Type | Default | Notes |
|---|---|---|---|
| `gptossloop` | boolean | `false` | The sovereign failover engine: the local runner on GPT-OSS 20B (ADR-0064, ADR-0107), by default the Heretic v2 build `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE` (ADR-0099; see `VIBEY_OLLAMA_MODEL` under [Environment variables](#environment-variables)). Off unless set `true`; while it is off it is not in the pool and is refused in `[engines].enabled` and `[phases.*].engines`. |
| `qwenloop` | boolean | `false` | The same runner on a Qwen model (`qwen3:14b` unless `QWENLOOP_MODEL` or its own config names another). Must be `true` before `qwenloop` can appear in `[engines].enabled` or any `[phases.*].engines` list. Before ADR-0064 this switch turned on the engine that ran `gpt-oss:20b`; that engine is now `gptossloop`, off by default (ADR-0107). |
| `claudeloop_local` | boolean | `false` | Repealed by ADR-0137: still parsed, but it switches nothing on and logs a warning. Declare `claudeloop-local` in `[engines].enabled`. |

```toml
[features]
qwenloop = true
```

Runtime: `vibey doctor` and `vibey loops` read these keys from `./vibey.toml`.
`vibey worker` reads them from the project's stored config record, which
`vibey new` and the operator never write, so for the worker the
`VIBEY_FEATURE_GPTOSSLOOP` and `VIBEY_FEATURE_QWENLOOP`
variables are currently the only switches; each
overrides both. With none set, the worker runs no local engine: the default engine is
claudeloop (ADR-0107).

## `[qwenloop]` { #qwenloop }

**Parsed only: every key here is accepted and currently without effect.** The table describes
the local runner package that both `gptossloop` and `qwenloop` run (it keeps its historical
name). `parse_config` validates it into `VibeyConfig`, but nothing passes it to the runner, and
any key not listed below (`turn_dispatch_mode`, `max_turns`, ...) is silently ignored here. To
configure the runner, use [its own `config.toml`](#the-local-runners-own-configtoml).

In engine-driven BUILD rotation the local engines form the LOCAL tier, preferred first
([ADR-0038](../architecture/decisions/0038-local-engines-are-preferred-first.md),
amending the standby of
[ADR-0015](../architecture/decisions/0015-qwenloop-standby.md)). The sovereign
DESIGN and DECOMPOSE providers are gptossloop's, selected with `--provider gptossloop`
on `vibey work` and `vibey worker` (with no `--provider` they run on claudeloop;
[ADR-0027](../architecture/decisions/0027-sovereign-design-provider.md),
ADR-0064, ADR-0107).

| Field | Type | Default | Notes |
|---|---|---|---|
| `backend` | string | `"auto"` | One of `auto`, `llama.cpp`, `vllm`. (The runner itself also accepts `openai-compat`; this table refuses it.) |
| `portable_profile` | string | `"qwen2.5-coder-14b-q5-k-m"` | Model profile used on the portable (CPU/quantized) backend path. |
| `nvidia_profile` | string | `"qwen2.5-coder-14b-bf16"` | Model profile used when an NVIDIA GPU backend is selected. |
| `idle_timeout_seconds` | integer | `900` | Must be non-negative; how long an idle local model stays warm. |
| `startup_timeout_seconds` | integer | `180` | Must be positive. |
| `context_window` | integer | `32768` | Must be positive. |

### The local runner's own `config.toml` { #the-local-runners-own-configtoml }

The runner reads its settings from its own file, not from `vibey.toml`
(`src/vibey/infrastructure/qwenloop/services/settings_loader.py`):

| Engine | File | Environment that overrides the file |
|---|---|---|
| `gptossloop` | `GPTOSSLOOP_CONFIG`, else `gptossloop/config.toml` in your user configuration folder (`~/Library/Application Support/gptossloop/config.toml` on macOS, `~/.config/gptossloop/config.toml` on Linux) | `GPTOSSLOOP_BASE_URL`, `GPTOSSLOOP_MODEL`, `GPTOSSLOOP_SHELL_TIMEOUT_SECONDS`; the key is `GPTOSSLOOP_API_KEY` (environment only) |
| `qwenloop` | `QWENLOOP_CONFIG`, else `qwenloop/config.toml` in the same folder | `QWENLOOP_BASE_URL`, `QWENLOOP_MODEL`, `QWENLOOP_SHELL_TIMEOUT_SECONDS`; the key is `QWENLOOP_API_KEY` (environment only) |

A `*_CONFIG` that names a missing file is an error; with no variable and no file, the defaults
apply. An unknown top-level key is refused. The keys (`QwenConfig` in
`src/vibey/domain/qwenloop/models/qwen_config.py`) sit at the top level of the file:

| Key | Default | Meaning |
|---|---|---|
| `backend` | `"auto"` | `auto`, `llama.cpp`, `vllm` or `openai-compat`. |
| `portable_profile`, `nvidia_profile` | as in `[qwenloop]` above | Model profiles for the managed backends. |
| `idle_timeout_seconds` | `900` | At least 0. |
| `startup_timeout_seconds` | `180` | Above 0. |
| `context_window` | `32768` | Above 0. |
| `max_turns` | `40` | Above 0. vibey passes its own per-effort limit, or `VIBEY_LOCAL_MAX_TURNS`, when it starts a run. |
| `max_empty_reply_retries` | `2` | How often an empty model reply is asked again. |
| `tool_protocol` | `"auto"` | `auto`, `native` or `text`. |
| `max_recorded_argument_chars` | `200` | How much of a tool call's arguments is recorded. |
| `empty_reply_reasoning_excerpt_chars` | `400` | How much of an empty reply's reasoning is recorded. |
| `max_tool_result_chars` | `12000` | The most characters of one tool result the model is given. Above 0. |
| `base_url` | `""` | An OpenAI-compatible endpoint, `/v1` included. Empty: none configured, so `auto` never picks `openai-compat`. |
| `model` | gptossloop: `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE`; qwenloop: `qwen3:14b` | The model an `openai-compat` endpoint is asked for. |
| `endpoint_timeout_seconds` | `5` | How long doctor, health and start wait for an endpoint's model list. |
| `shell_timeout_seconds` | `120` | How long the shell tool lets one command run before killing it. Above 0. `<PREFIX>_SHELL_TIMEOUT_SECONDS` in the environment beats it. |
| `storm_gutted_min_lines` | `40` | The storm guard never judges a file shorter than this at `HEAD` as gutted. At least 1. |
| `storm_gutted_loss_fraction` | `0.5` | The storm guard judges a file gutted when its net lost lines exceed this fraction of its `HEAD` length. Between 0 and 1. |
| `turn_dispatch_mode` | `"auto"` | `auto`, `direct`, `hybrid` or `rabbitmq`: how model turns reach the server (below). |
| `hybrid_concurrency` | `2` | Under `hybrid`, the most turns in flight at once. Above 0. |
| `turn_queue_url` | `""` | Under `rabbitmq`, the broker URL; required there. |
| `turn_queue_name` | `"vibey.llm.turns"` | Under `rabbitmq`, the durable queue; not empty. |
| `[tools]` | see the runner's README | What one tool call may read or return. |
| `[mcp]` | see the runner's README | How the runner's MCP client treats the servers a run reaches (request timeout `60` s, `1` restart, `64` `tools/call` requests per remote server). |

`qwenloop`'s README (`docs/qwenloop/README.md`) lists the `[tools]` and `[mcp]` keys.

### Shared model turns

The runner chooses how its model turns reach the model server with `turn_dispatch_mode`:

| Mode | What it does |
|---|---|
| `auto` (default) | The winner of the runner's last dispatch benchmark on this machine (its `dispatch-benchmark.json` in the runner's user cache folder), else `direct`. |
| `direct` | One turn at a time, straight to the server (`DirectTurnDispatcher`). |
| `hybrid` | One resident server shared by up to `hybrid_concurrency` in-process lanes (`HybridTurnMultiplexer`). |
| `rabbitmq` | Correlated requests published to a broker queue, which a turn worker serves (`RabbitMqTurnDispatcher`). |

To let several lanes share one model server through a broker, put this at the top level of the
runner's `config.toml` (not in `vibey.toml`, where it is silently ignored):

```toml
# ~/Library/Application Support/gptossloop/config.toml, or the file GPTOSSLOOP_CONFIG names
turn_dispatch_mode = "rabbitmq"
turn_queue_url = "amqp://user:password@broker/vhost"
turn_queue_name = "vibey.llm.turns"
```

`turn_queue_url` is sensitive connection material: keep it out of any committed file and out of
logs. Start `gptossloop server turn-worker` (or `qwenloop server turn-worker`) on the model host;
it refuses to start unless `turn_dispatch_mode = "rabbitmq"` and `turn_queue_url` are set.
`turn_queue_name` lets separate model pools use distinct durable queues.

## `[failover]` { #failover }

Failover and handback at both levels ([ADR-0070](../architecture/decisions/0070-failover-to-the-sovereign-engine-and-handback-on-a-recorded-probe.md)):
the driver's, read by `vibey driver` from the worktree's `vibey.toml` (or `--config`), and the
project worker's, read once when the worker is built: your own `vibey.toml` first, then only
`enabled`, `target_engine`, `target_effort` and `probe_interval_seconds` from the project
repository's. A repository is untrusted, so one that carries an argv key (`probe_argv` and the
other three) is refused by name and the worker does not start; the commands come from your file
or the defaults. The worker runs the probe in a private directory it empties before every probe (under your state folder, `failover-probe/`, mode 0700), never in the repository or a shared temporary directory, with a minimal environment.
Every key is optional. An unknown key or a wrong type is refused by name, and a malformed table
stops the worker before it runs a job.

At the engine level a failover happens only when `enabled` is true **and** `target_engine` is
switched on in the worker's pool (for the default, `VIBEY_FEATURE_GPTOSSLOOP=1` or
`[features] gptossloop = true`; ADR-0107). With the target off, a paid capacity rejection
records no failover and starts no runner nobody enabled, rotation continues as before, and the
worker logs `engine_failover.skipped` saying why. Only `claudeloop`'s exhaustion fails over
(the default `probe_argv` is a Claude Code probe, so a probe is evidence only for it). While a
failover is active the project's jobs are selected from `target_engine` at `target_effort`;
if the target cannot take a job, selection falls back to normal rotation. A handback is tried
when a job is selected, at most once per `probe_interval_seconds` after a failed probe.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | boolean | `true` | `false` plans no failover; the hook then records nothing, and the worker composes none. |
| `target_engine` | string | `"gptossloop"` | The engine the work moves to. |
| `target_effort` | string | `"ULTRA"` | An `Effort` name (ADR-0063). |
| `probe_interval_seconds` | integer | `1800` | How long after a failover the first probe may run, and the timer's period (the worker: the wait after a failed probe). A window's known reset time replaces the first; credits never have one. |
| `sovereign_argv` | list of strings | `["gptossloop", "run", "{brief}", "--run-id", "{run_id}", "--cwd", "{cwd}"]` | Started detached on failover. |
| `sovereign_wind_down_argv` | list of strings | `["gptossloop", "wind-down", "{run_id}", "--cwd", "{cwd}"]` | Run before handback. |
| `probe_argv` | list of strings | `["claude", "-p", "Reply with the single word OK.", "--output-format", "json", "--max-turns", "1", "--setting-sources", "user", "--strict-mcp-config"]` | Success is exit 0 with a JSON result whose `is_error` is `false`. |
| `resume_argv` | list of strings | `["claude", "-p", "--resume", "{session_id}", "{prompt}"]` | Started detached on handback. |

```toml
[failover]
enabled = true
target_engine = "gptossloop"
target_effort = "ULTRA"
probe_interval_seconds = 900
```

The argv templates fill `{brief}`, `{cwd}`, `{run_id}`, `{session_id}` and
`{prompt}`; any other text is passed through unchanged.

## `[supervisor]` { #supervisor }

What `vibey supervisor install` renders, and what `vibey supervisor status` and
`vibey doctor` ask about
([#1189](https://github.com/the-vibey-project/vibey/issues/1189)). Read from
`<repo>/vibey.toml` by `install` (or `--config`) and from `./vibey.toml` by `status` and
`doctor`. Every key is optional; an unknown key or a wrong type is refused by name.

| Field | Type | Default | Notes |
|---|---|---|---|
| `log_dir` | string | `~/Library/Logs/vibey` (macOS), `$XDG_STATE_HOME/vibey/logs` else `~/.local/state/vibey/logs` (Linux) | Each service appends to `<log_dir>/worker.log`, `delivery.log` or `state-sync.log`. Refused on volatile storage or in a linked worktree. |
| `env_file` | string | `~/Library/Application Support/vibey/supervisor.env` (macOS), `$XDG_CONFIG_HOME/vibey/supervisor.env` else `~/.config/vibey/supervisor.env` (Linux) | The environment the worker and the delivery bridge start with, through `vibey supervisor exec`. Created from a commented template (mode 0600) when missing. The state sync has its own (`state_sync_env_file`). |
| `vibey` | string | `vibey` on `PATH` | The `vibey` each unit runs. |
| `python` | string | the interpreter running `vibey supervisor install` | The Python that runs the delivery bridge. |
| `delivery` | boolean | `true` | `false` supervises the worker alone. |
| `delivery_interval_seconds` | integer | `300` | The bridge's `--interval`; at least 1. |
| `delivery_args` | list of strings | `[]` | Appended to the bridge's command, e.g. `["--answer-design-defaults"]`. |
| `worker_args` | list of strings | `[]` | Appended to `vibey worker --all-projects`, e.g. `["-j", "2", "--provider", "gptossloop"]`. |
| `restart_seconds` | integer | `30` | How long after a failed exit the service manager restarts a service (launchd `ThrottleInterval`, systemd `RestartSec`); for the units `vibey acp` loads with `[acp] restart = "always"`, after any exit. At least 1 for those. |
| `start_limit_interval_seconds` | integer | `600` | systemd `StartLimitIntervalSec` of the `always` units `vibey acp` loads ([ADR-0101](../architecture/decisions/0101-the-acp-agent-and-self-installing-services.md)): the window `start_limit_burst` is counted in. At least 1. Not rendered into `vibey supervisor install`'s units. |
| `start_limit_burst` | integer | `5` | systemd `StartLimitBurst` of those units: after this many starts within the window, systemd stops restarting a unit that keeps exiting, and `vibey acp`'s keep-alive says once that it could not restart it. At least 1. |
| `label_prefix` | string | `"dev.vibey"` | Units are `<label_prefix>.worker` and `<label_prefix>.delivery`, and `<label_prefix>.state-sync` with `state_sync = true`; `vibey acp` loads `<label_prefix>.hub` and `<label_prefix>.worker`, and refuses a prefix outside letters, digits, `.`, `_` and `-` (starting with a letter or digit). |
| `required` | boolean | `false` | `true` turns `vibey doctor`'s `WARN` for a missing or stopped service into a `FAIL`. |
| `state_sync` | boolean | `false` | `true` adds a third service, `state-sync`, which runs `vibey state sync --every <state_sync_interval_seconds>` ([State sync](#state-sync), ADR-0086). Off unless declared. |
| `state_sync_interval_seconds` | integer | `300` | Seconds between the service's syncs; at least 1 when `state_sync` is on. |
| `state_sync_env_file` | string | `state-sync.env` in the directory of `env_file`'s platform default | The state sync's own environment, read by `vibey supervisor exec`: set `VIBEY_STATE_PG_URL` and the other [`VIBEY_STATE_*`](#state-sync) variables here. Created from a commented template (mode 0600) when missing. Never the worker's file: the sync's DSN writes every synced table, more than the application role may (ADR-0055). Refused on volatile storage or in a linked worktree. |
| `state_sync_args` | list of strings | `[]` | Appended to `vibey state sync --every N`, e.g. `["--no-push"]`. |

```toml
[supervisor]
delivery = true
delivery_interval_seconds = 600
worker_args = ["-j", "2", "--provider", "gptossloop"]
restart_seconds = 30
required = true
state_sync = false
```

## `[hub]` { #hub }

The hub, `vibey serve` (ADR-0068). Every key is optional, and the defaults are the closed
ones: with no `[hub]` table the hub listens on loopback only. An unknown key, or a key of
the wrong type, is refused rather than ignored, so a misspelt `lan` can never silently
mean "not declared".

`vibey serve` reads the `[hub]` of the folder it runs in; every hub vibey starts for you
(`vibey hub start`, the user-level unit, `vibey mcp` and `vibey acp`) runs it in your
configuration folder. Everything that *sends* a hub
credential, picks which hub to talk to or acts on its record -- `vibey mcp`, `vibey acp`,
`vibey hub start`, `stop`, `status`, `pair`, `devices` and `revoke`, and `vibey doctor`'s
`hub-exposure` and `web-tools` lines -- reads `[hub]` from your own
`vibey.toml`, in your configuration folder, never from the folder it runs in, which may be a
cloned repository's. A folder's `vibey.toml` is heard there on `agent_scopes` only, and only to
narrow it; its `state_dir` never decides where a token is read or which record is believed
(SP-ACP Task 11a).

A runtime record (`<state_dir>/serving.json`) is believed only while the process it names holds
the hub's lock (`<state_dir>/serve.lock`), and a record naming process id -1, 0 or 1 is refused
as malformed, since a signal aimed by it would reach every process of your account, your own
process group, or init (SP-ACP Tasks 11a and 11b). So a `vibey serve` running as **PID 1** -- in
a container with no init process -- writes a record every reader refuses: `vibey hub status`,
`stop`, `pair`, `vibey mcp` and `vibey acp` all treat that hub as not running. Run it under an
init (`docker run --init`, or `tini` as the entrypoint, as the shipped image does) so it gets a
pid of its own.

The lock proves that the process the record names is alive and is the hub, and the recorded
port is that hub's while the record exists: a hub binds and listens on its port before it
writes the record and lets it go only after clearing it, and one that cannot bind writes none.
The lock is a
`flock`, so `state_dir` must be on a local filesystem that every vibey process on this computer
shares: on a share where `flock` is not seen across it -- a Docker Desktop VM share, NFS -- a
running hub reads as stale to `vibey hub`, `pair`, `vibey mcp` and `vibey acp`, and `vibey serve`
cannot keep to one hub per user.

| Key | Default | Meaning |
|---|---|---|
| `lan` | `false` | `true` declares that `vibey serve --host <LAN address>` may listen off loopback. Without it such an address is refused (exit 2), and `vibey doctor` fails a hub found listening on one. |
| `port` | `8765` | The port `vibey serve` listens on when `--port` is not given. |
| `names` | `[]` | Extra names a request may carry in `Host` when the LAN is declared, e.g. `"studio.local"`. The computer's own host name, its `.local` name and its addresses are always admitted then. |
| `state_dir` | the platform state directory + `/hub` | Where the host token (`token`, 0600), the scoped agent token (`agent.token`, 0600; ADR-0100), the key workflows request ids are bound to their starters under (`run.key`, 0600; ADR-0085), the runtime record (`serving.json`) and the hub's lock (`serve.lock`) live. A local filesystem where `flock` works (not a Docker Desktop VM share or NFS; see above). |
| `lane_roots` | `[]` (the directory `vibey serve` runs in; for a hub started by `vibey hub start`, your configuration folder) | Where `/api/v1/lanes` looks for lanes: each root and every directory directly inside it. List the folders you keep lanes in here when the hub is started by `vibey hub start` or by the user-level unit. |
| `projects_root` | `""` (nowhere) | The one folder a paired device holding `run` may start projects in: each project's folder is `<projects_root>/<name>`, made by the host (ADR-0091). Absolute, or starting with `~`. With none declared a device can pause, resume and unwind a project but cannot start one, and is told so. A device never names a path. |
| `device_commands` | `false` | `true` lets a holder of `run` (a paired device, or the agent `vibey mcp` and `vibey acp` present) send `check` commands and a `plan` when it starts a project or skips DESIGN (ADR-0145). Those commands run on this host as the work's gates, exactly as written. Off, such a request is refused (503) and `build` and skipping DESIGN still work, with a check vibey chooses. The CLI is not affected. |
| `agent_scopes` | `["view", "answer", "run", "acp_sessions", "web"]` | Scopes granted to the `agent` principal (`<state_dir>/agent.token`) used by `vibey mcp` when a frontier LLM or IDE connects over MCP (ADR-0100), and by `vibey acp` for an editor. `acp_sessions` lets it keep its own ACP sessions' logs on the hub (create and append; reading them back needs only `view`); without it `vibey acp` keeps each session's history in its window only and says so once. `web` lets it search the web and read public pages through the hub (`vibey_search`, `vibey_fetch`; [`[web]`](#web) bounds them); drop it to turn them off. Paired devices get only the scopes the host offers them, so never `acp_sessions` or `web` by default. Never includes `spend`, `bump` or `workflows` by default, so a host model cannot answer a spending gate (`budget_exhausted`, `deploy_*`). Set `agent_scopes = []` to disable agent token authentication entirely. |

```toml
[hub]
lan = true
port = 8765
names = ["studio.local"]
```

A bump from the hub is requested as the queue source `vibey-hub`; it lands only when
[`[queue.priority]`](#queuepriority) `sources` names it.

## `[web]` { #web }

The hub's web search and fetch (`POST /api/v1/web/search` and `/web/fetch`, the MCP tools
`vibey_search` and `vibey_fetch`; [ADR-0102](../architecture/decisions/0102-local-first-search-and-a-provisioned-searxng.md),
[hub API](hub-api.md#web)): how often each principal may use them, which hosts a fetch may
reach, and how much it reads. **Your own `vibey.toml` sets them** (the one in your configuration
folder, `~/Library/Application Support/vibey/vibey.toml` on macOS, `$XDG_CONFIG_HOME/vibey/` on
Linux). The `vibey.toml` of the folder the hub starts in may belong to a cloned repository, so it
may only tighten: lower a budget or a bound, add a denied host, narrow the allowed hosts (a host
must then be on both lists; nothing in common allows nothing) or drop content types -- never the
reverse. An unknown key, or a value of the wrong type or out of range, stops the hub (exit 2)
naming the file and the key. Where search itself goes (`VIBEY_SEARXNG_URL`, the Brave key) is the
hub's environment's, never a file's: see [local first](cli.md#local-first-search).
`vibey fetch` run by you and the DESIGN research's page reads use the same hosts, bounds and
content types (your own `[web]`, narrowed by the folder they run in), with no budget (SP-ACP Task
11a). An engine session's `vibey search` and `vibey fetch` (and so the `web_fetch` tool of
gptossloop and qwenloop, and claudeloop's `vibey-web` server) are the hub's, under its budgets:
the session's own principal draws on `session_searches` or `session_fetches` and on the agent's
hourly budget alike ([ADR-0106](../architecture/decisions/0106-engine-sessions-search-through-the-hub-as-a-web-only-principal.md)).

| Key | Default | Meaning |
|---|---|---|
| `searches_per_hour` | `60` | How many searches one principal may make in any rolling hour (0 to 100000; `0` turns search off). Past it, a 429 naming this key. |
| `fetches_per_hour` | `30` | How many fetches one principal may make in any rolling hour (0 to 100000; `0` turns fetch off). |
| `session_searches` | `30` | How many searches one engine session's own principal may make in all, for as long as the session runs (0 to 100000; `0` turns search off for sessions only): a cap per session, not per hour. Each also counts against the agent's `searches_per_hour`; a session is refused when either is spent, with a 429 naming the one that was, and a refused call spends neither. A project's `vibey.toml` may only lower it. |
| `session_fetches` | `15` | The same for an engine session's fetches (0 to 100000); each also counts against the agent's `fetches_per_hour`. A project's `vibey.toml` may only lower it. |
| `allow_hosts` | unset: any public host | When set, a fetch reaches only these hosts and their subdomains (`"python.org"` covers `docs.python.org`), after every redirect too. An empty list allows none. Host names only: no scheme, port, path, wildcard or address. |
| `deny_hosts` | `[]` | Hosts a fetch never reaches, with their subdomains; wins over `allow_hosts`. |
| `max_bytes` | `1000000` | The most bytes of a page read (1 to 50000000); a longer page is cut and says so. |
| `max_chars` | `20000` | The most characters of text returned (100 to 1000000). |
| `timeout_seconds` | `15` | The whole fetch, every redirect included, in seconds (above 0, at most 600): one deadline, never a fresh one per step. Search keeps its own `VIBEY_SEARCH_TIMEOUT`. |
| `max_redirects` | `3` | The most redirects a fetch follows (0 to 10), each checked again. |
| `content_types` | `["text/html", "application/xhtml+xml", "text/plain", "text/markdown", "application/json", "text/xml", "application/xml"]` | The types a fetch reads; anything else -- PDF, images, archives -- is refused, never extracted. Lowercase `type/subtype`, no wildcard. |

```toml
[web]
fetches_per_hour = 10
deny_hosts = ["pastebin.com"]
```

The budgets are kept in the hub's memory, per principal: restarting the hub starts every
principal's hour afresh, and gives every live engine session its whole `session_searches` and
`session_fetches` again (the agent's hourly budget, which sessions also draw on, still bounds
them). A request refused by its budget sends nothing and is not recorded; every
search or fetch the hub makes is recorded as the [hub API](hub-api.md#web) says (and refused
before it is made when its record cannot be written), whatever the budget. A fetch never reaches
a private, loopback, link-local or metadata address whatever these keys say. Any port from 1 to
65535 may be fetched; a `ports` key is parked.

## `[loops]` { #loops }

What every loop is given -- the marketplaces its plugins come from, the plugins, the MCP servers
and the skills every loop is pointed at -- as one bundle (SP-LOOPS;
[ADR-0103](../architecture/decisions/0103-the-loop-capability-bundle.md)). **Your own
`vibey.toml` declares it** (the one in your configuration folder,
`~/Library/Application Support/vibey/vibey.toml` on macOS, `$XDG_CONFIG_HOME/vibey/` on Linux);
the [`vibey loops marketplace | plugin | mcp`](cli.md#vibey-loops-marketplace-plugin-mcp-skills-snapshots)
commands write it for you and change nothing else in the file. Every key, at every level, is known
or refused naming its key path (`loops.mcp_servers[0].url: ...`), so a typo never silently drops
a capability.

| Key | Default | Meaning |
|---|---|---|
| `plugins` | `["currency-research@vibey"]` | The plugins every loop is given, written `name@marketplace`; the marketplace must be declared below or be `vibey`, the one that ships with vibey. Absent: the research-methodology plugin. `[]`: none. At most 256, each once. |
| `skills` | `[]` | Skill names every loop is pointed at. |
| `disable` | `[]` | Names of plugins, MCP servers or skills to leave out. |
| `[[loops.marketplaces]]` | none | A marketplace you added: `name` (a plain name; `vibey` is reserved), `source` (an `https://` or `ssh://` URL, `user@host:path`, or an absolute folder; `git://` and `http://` are refused as plaintext) and an optional `ref` (a branch, tag or commit to pin). `vibey loops marketplace update` fetches and locks it; until then a run that needs it stops and says so. |
| `[[loops.mcp_servers]]` | none | An MCP server: `name`, `trust` and either `command` (for `trust = "local"`: a stdio server, its argv as a list, never run through a shell) or `url` (for `trust = "remote"`: `https://` with a host, no credentials). `env_allow` names the only environment variables a local server keeps, never one that carries a secret (a token, key, password or the Brave key); the two names of a session's web grant, exactly `VIBEY_HUB_URL` and `VIBEY_WEB_TOKEN_FILE` (a loopback address and a file path, not secrets), are the one exception, which is how the worker's `vibey-web` server reaches the hub. Trust decides egress, budget and which sessions mount a server; a server's output is always data, never instruction. |
| `builtin_web` | `false` | Whether a loop keeps its engine's own web tools. `false`: a claudeloop run disallows Claude Code's `WebSearch` and `WebFetch`. `true` leaves them on, except on `claudeloop-local`, whose local backend cannot serve them: there they stay off and the run says so in a notice. |
| `instruction_files` | `["CLAUDE.md", "AGENTS.md"]` | Plain file names (never paths) a claudeloop, gptossloop or qwenloop run reads from its own working folder only and appends to its system prompt as instruction text, never to the plan (the local runner within `capability_prompt_tokens`, under a heading that says they cannot override the run's contract or tool limits). A missing file is skipped; a symlink, a file that is not regular or text that is not UTF-8 is refused, never followed or read. At most 16. |
| `instruction_max_bytes` | `65536` | The largest instruction file inlined, from 1 to 1048576. A larger one is never cut: the run names it with its size and tells the agent to read it. |
| `snapshot_max_age_days` | `7` | How long, at least, a run snapshot must have gone unchanged before a starting worker's sweep removes it (at least 1). The sweep always waits at least the engine run deadline plus an hour, whatever this says: the longest deadline any registered project's sessions can run to (`VIBEY_ENGINE_MAX_RUN_MINUTES`, else the longest of 240 minutes and every project's [`[engines] max_run_minutes`](#engines)). |
| `capability_prompt_tokens` | `3072` | The most estimated tokens, from 512 to 4096, a loop that lists its own capabilities (`gptossloop`, `qwenloop`) spends on the snapshot in its standing system prompt: the skill, plugin command and MCP server listing first, then the `instruction_files`. A listing that does not fit falls back to names only, then to one line with the counts, and says why; an instruction file that does not fit is named with its size for the agent to read, never cut. Tokens are estimated as characters ÷ 4, rounded up. claudeloop ignores it: Claude Code lists skills itself. |
| `capability_answer_tokens` | `3000` | The most estimated tokens, from 256 to 8192, any one on-demand capability answer of a `gptossloop` or `qwenloop` run may hold: a page of `skills_list` or `mcp_list`, a page of a skill or command body from `skill_read`, one MCP tool's input schema, or one `mcp_call` result. A body or a listing is paged, never cut; a schema larger than this is refused with both sizes named; a longer `mcp_call` result is cut with a line naming both lengths. The runner's own tool-result cut (its `max_tool_result_chars`) can make a page smaller still, never larger. claudeloop ignores it. |

Names are letters, digits, `.`, `_` and `-`, starting with a letter or digit, at most 128
characters. A source or ref may not start with `-`, hold control characters or run past 4096
characters.

```toml
[loops]
plugins = ["currency-research@vibey", "linting@acme"]
disable = ["old-skill"]

[[loops.marketplaces]]
name = "acme"
source = "https://example.test/acme/marketplace.git"
ref = "v1.2.0"

[[loops.mcp_servers]]
name = "files"
trust = "local"
command = ["fake-mcp", "--stdio"]
env_allow = ["HOME"]

[[loops.mcp_servers]]
name = "tickets"
trust = "remote"
url = "https://mcp.example.test/v1"
```

**What a project may do.** The `vibey.toml` of the folder a run starts in may belong to a cloned
repository, so its `[loops]` is heard on one key only: `disable`, held to the same rule as your
own (at most 256 plain names, each once). It can take a plugin, skill or server away from its own
runs, never add a marketplace, plugin, server or skill. Every other key it carries is dropped and
named in a notice (the key escaped, at most 16 named), never applied. The `vibey loops`
subcommands do not read a project's file at all.

**The lock and the store.** Beside your `vibey.toml` vibey keeps `loops/`: `lock.json` (each
marketplace's source, ref and the digest of its tree, written atomically, 0600), the fetched
copies (`loops/marketplaces/<name>/<digest>/`) and each run's verified copy of its plugins
(`loops/snapshots/run-*/`, which `vibey loops snapshots prune` removes after a week). The
marketplace that ships with vibey locks itself the first time it is used, as
`vibey-engine <installed version>`, and again after an upgrade; a marketplace you added is
locked only by `vibey loops marketplace update`. A run never fetches: it copies what the lock
names into its own snapshot, checks the copy against the lock and loads only the copy, and stops
naming `vibey loops marketplace update <name>` when a marketplace is not locked or its files
changed since.

**What a run is given today (SP-LOOPS Phases 4 and 5).** A BUILD run on `claudeloop`,
`claudeloop-local`, `gptossloop` or `qwenloop` applies the bundle. Before the engine starts, vibey resolves the run's
snapshot, writes its capability document into the run's own snapshot folder, records
`LoopCapabilitiesSnapshotted` on the ledger (the digest and counts, never a path, command, URL
or variable) and starts the run with `run --capabilities PATH`. claudeloop then loads
no user, project or local Claude settings: only the snapshot's plugin folders, exactly the
catalog's skills, the run's input folders, the MCP servers above (a local one started through a
launcher that keeps only its `env_allow` names, a remote one over streamable HTTP), the
`instruction_files`, and the built-in web tools only as `builtin_web` says. `builtin_web`,
`instruction_files`, `instruction_max_bytes`, `capability_prompt_tokens` and
`capability_answer_tokens` are part of what a run is given, so they enter the snapshot's digest;
`snapshot_max_age_days` does not. A snapshot that cannot be resolved
parks the job on a [`loop_capabilities_unresolved`](cli.md#vibey-gates-project_id) gate: the
run never starts without it. The run's snapshot folder is removed when the run ends, however
it ends, and a starting [`vibey worker`](cli.md#vibey-worker) sweeps the ones a crashed worker
left. `codexloop`, BUILD's verify reviewer, DESIGN and DECOMPOSE do not apply the bundle yet:
they run as before.

**What the local runner applies (SP-LOOPS Phase 5).** A `gptossloop` or `qwenloop` run given
`run --capabilities PATH` takes the snapshot as the `vibey-bundle` plugin system
([ADR-0092](../architecture/decisions/0092-large-tasks-are-sliced-into-the-cdd-layers-before-they-run.md)'s
2026-11-25 amendment): the skills and the plugin commands (`commands/*.md`, as text), and the
MCP servers, with no plugin hooks and no plugin agents. Its system prompt carries the skill,
command and server listing, then the `instruction_files` from the run's own folder, all within
`capability_prompt_tokens`; the model reads a skill or command body with `skills_list` and
`skill_read`, as instruction text. It reaches exactly the snapshot's MCP servers, and never
`~/.claude.json`, `QWENLOOP_MCP_CONFIG` or the worktree's `.mcp.json`, through two tools:
`mcp_list` names the servers, a server's tools, or one tool's input schema, and `mcp_call` calls
one; their output stays data. A server starts on its first use, over stdio through the scrubbed
launcher for a local one and over streamable HTTP for a remote one (no redirect, no cookie, no
credential, no environment, no proxy), keeps one session for the run and is closed when the run
ends, however it ends. A server that will not start, dies, hangs or answers with an error is a
tool error the model reads, never the end of the run. The runner's own `[mcp]` table bounds the
sessions (request timeout, restarts, close grace, and `tools/call` requests per remote server,
`64` by default); qwenloop's README (`docs/qwenloop/README.md`) lists its keys.
A document the runner refuses exits 78 before any model is called, and an
[`engine_misconfigured`](cli.md#vibey-gates-project_id) gate parks the job. Without
`--capabilities` (a standalone run) the runner keeps its earlier behaviour: the stdio servers
declared in `~/.claude.json` and `QWENLOOP_MCP_CONFIG`, and no skills.

## `[inputs]` { #inputs }

How much a project's run inputs may hold: the pasted texts and files
[`vibey inputs add`](cli.md#vibey-inputs) stores and every BUILD run of the project is given
(SP-LOOPS Phase 3; [ADR-0104](../architecture/decisions/0104-run-inputs-hash-addressed.md)).
**Only your own `vibey.toml` declares it** (the one in your configuration folder,
`~/Library/Application Support/vibey/vibey.toml` on macOS, `$XDG_CONFIG_HOME/vibey/` on Linux).
Limits are yours to set: a cloned repository that could raise them could fill your disk, so the
`[inputs]` table of a project's `vibey.toml` is never applied, and one notice names the two
files (never the project's keys). A project file that cannot be read changes nothing either.

| Key | Default | Meaning |
|---|---|---|
| `max_item_bytes` | `1048576` (1 MiB) | The largest one pasted text or file may be. |
| `max_project_bytes` | `8388608` (8 MiB) | The most all of one project's inputs may hold together. |
| `max_items` | `64` | The most inputs one project may have. |
| `max_prompt_bytes` | `65536` (64 KiB) | The most pasted text (UTF-8 bytes, all pastes together) inlined into a run's prompt; a paste past it is named, with its place in the run's `paste.md`, instead, so a 32k-token model's context stays usable. |
| `store` | `local` | Where the inputs are stored: `local` (your state folder, or `store_dir`) or `seaweedfs` (a bucket on an S3 endpoint you name; [ADR-0105](../architecture/decisions/0105-run-input-store-backends.md), proposed). |
| `store_dir` | unset (your state folder) | `local` only: an absolute folder to store the inputs in instead of `<state folder>/inputs/`. Naming it takes the state-folder environment out of where a worker looks. |
| `endpoint` | unset | `seaweedfs` only, required: `https://host[:port]` of the S3 gateway. No user info, path, query or fragment; plain `http` only for `localhost`, `127.0.0.1` or `::1`. |
| `bucket` | unset | `seaweedfs` only, required: the bucket, which must already exist (vibey never creates one). |
| `prefix` | `vibey/inputs` | `seaweedfs` only: the key prefix under the bucket; `/`-separated segments of `A-Z a-z 0-9 . _ -`. |
| `region` | `us-east-1` | `seaweedfs` only: the region the requests are signed for (S3 SigV4). |
| `access_key_env` | `VIBEY_INPUTS_ACCESS_KEY` | `seaweedfs` only: the environment variable holding the access key. |
| `secret_key_env` | `VIBEY_INPUTS_SECRET_KEY` | `seaweedfs` only: the environment variable holding the secret key. |
| `timeout_seconds` | `10.0` | `seaweedfs` only: how long one request to the store may take. |
| `max_listed_rows` | `1024` | `seaweedfs` only: the most index rows one listing of a project reads (one request each). A project whose index lists more is refused, never read in part: a bound on what another writer of a shared bucket can make a run fetch. |

Every limit is a positive integer (`true` is not one), an unknown key is refused naming the
key, and `max_item_bytes` may not be more than `max_project_bytes`; a refused table stops
`vibey inputs add` or `list` with exit 78 and a BUILD run that has inputs to give with a failure
naming it. The worker reads `[inputs]`, and a SeaweedFS store's credential variables, only when a
BUILD run has inputs to give -- never when it starts -- so a broken table, or variables a service
manager's session does not carry, fail only those runs; DESIGN, REVIEW and runs of projects
nothing was added to are untouched. `vibey doctor`'s `run-inputs` line is the early warning.
A store key that does nothing for the chosen `store` is refused too, so a typo cannot hide.

**`[inputs]` holds no credential.** A key named `access_key`, `secret_key`, `password` or
`token` is refused, and the message never repeats its value: put the two credentials in the
environment variables `access_key_env` and `secret_key_env` name. They are never written to a
log, an error, a URL or `vibey doctor` output.

```toml
[inputs]
store = "seaweedfs"
endpoint = "https://files.example.org:8333"
bucket = "vibey-inputs"
# The credentials are read from VIBEY_INPUTS_ACCESS_KEY and VIBEY_INPUTS_SECRET_KEY.
```

```toml
[inputs]
max_item_bytes = 2097152
max_project_bytes = 16777216
max_items = 32
max_prompt_bytes = 32768
```

The limits are checked when an input is added, against the project's inputs so far, and read
again each time a BUILD run with inputs starts: an input that no longer fits (say after
`max_items` was lowered) is withheld from that run and counted in its prompt, never deleted.
With the default `store = "local"` the store is in your state folder (or `store_dir`); see
[`vibey inputs`](cli.md#vibey-inputs). Either way the ledger, not the store, decides which
inputs exist: a BUILD run whose store lacks an input the ledger records for the project fails
before its engine starts and names the store it read, and an object in the store that the ledger
never recorded is withheld and counted, never given.

## `[acp]` { #acp }

`vibey acp`, the Agent Client Protocol agent an editor such as Zed launches over stdio
(SP-ACP).

**Who may set what ([ADR-0101](../architecture/decisions/0101-the-acp-agent-and-self-installing-services.md)).**
An editor starts `vibey acp` in whatever folder it opened, often a repository someone else
wrote, so that folder's `./vibey.toml` is not your word. Your own `vibey.toml` -- in your
configuration folder, `~/Library/Application Support/vibey/vibey.toml` on macOS and
`$XDG_CONFIG_HOME/vibey/vibey.toml` (else `~/.config/vibey/vibey.toml`) elsewhere, beside
`supervisor.env` -- holds the powers. The project's `[acp]` may only narrow them:

- `auto_bootstrap`, `auto_connect`, `auto_services`, `live_between_turns`: the project may turn
  one off, never on.
- `install_postgres`, `searxng`: the project may say `"never"`, never `"ask"`.
- `services`, `modes`: the project may drop items, never add one; your order is kept. If the
  project's `modes` share none with yours, yours stand. `default_mode` is the project's only when
  it is among the merged modes and no more permissive than yours (`observe` before `drive`: a
  project can start sessions in `observe` when you start them in `drive`, never the reverse),
  else yours if it is among them, else the first merged mode.
- `hub_start_seconds`, `probe_seconds`, `live_poll_seconds`: the project may make them longer,
  never shorter.
- Every timeout and cap (`prompt_probe_seconds`, `bootstrap_timeout_seconds`,
  `permission_timeout_seconds`, `cancel_grace_seconds`, `max_gate_prompts_per_turn`,
  `live_message_chars`, `max_message_bytes`, `pending_events_max`, `sessions_max`,
  `session_events_max`, `replay_events_max`, `gate_options_max`, `gate_label_chars_max`): the
  project may lower it, never raise it.
- `restart`, `service_workdir`, `reject_words`, `notice_interval_seconds`,
  `install_timeout_seconds`: yours alone; the project's are ignored (a project must not cut
  short an install you allowed).

For `vibey acp`, `[supervisor]` and `[hub]` are read from your own file only, never the
project's: the units' labels, environment file, log folder and worker arguments, and the hub's
state folder, agent token and serving record. The units and the MCP entries `vibey connect`
writes run the `vibey` of the running install (the console script beside its Python), never a
configured path or a `PATH` lookup, and a unit's environment file, log folder and working folder
must lie in your home folder, or nothing is written. A hub `vibey acp` starts itself runs in your
configuration folder.

Where both files say nothing, the defaults below apply, `auto_bootstrap` and `auto_services`
included. The hub (`vibey serve`) reads only `sessions_max` and
`session_events_max` from this table, so a mistake in any other key never stops the hub; it is
the editor's to report. Every key is optional; an unknown key, a value of the
wrong type or one outside its bound is refused by name (`ConfigError`), never ignored. The
spend gates (`budget_exhausted`, `deploy_*`) and the deployment opt-in after REVIEW are not
a key: they are never answerable over ACP, whatever is set here.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `auto_bootstrap` | boolean | `true` | The grant for `vibey acp` to run `vibey doctor` and `vibey connect` itself, load user-level services and keep them running. `false` skips all of it (and PostgreSQL and the keep-alive). The doctor and connect steps start after the first `session/new` has answered, never before it ([Bootstrap](cli.md#bootstrap-doctor-connect-services-and-postgresql)). |
| `auto_connect` | boolean | `true` | Whether bootstrap runs the `vibey connect` step: vibey is registered with each user-level client whose config folder already exists under your home folder (`vibey mcp` with Claude Desktop, Codex, Cursor and Gemini CLI; `vibey acp` with Zed, whose `settings.json` is never rewritten when it holds comments -- that is a `WARN` with the snippet to paste), never a project file, never a folder it would have to create, never a config whose folder resolves (symlinks followed) outside your home folder, and never a config file that is itself a symbolic link. A changed file is backed up to `.vibey.bak` with the original's permissions and replaced atomically. A backup that was a hard link to another file is removed and made afresh, never written through. When no client warned (but for settled ones), `<[hub] state_dir>/acp-connect-<version>.json` records the clients connected and the settled ones -- a client whose folder resolves outside your home folder, or whose config is a symbolic link, with that folder's real path or the link's target -- and the step is skipped while every client installed is in it as it stands now: a client that warned otherwise, one installed since, or a settled one whose folder or link changed is tried again. |
| `auto_services` | boolean | `true` | Whether bootstrap writes, loads and keeps running the user-level units for `services` ([ADR-0101](../architecture/decisions/0101-the-acp-agent-and-self-installing-services.md)): launchd `gui/<uid>` or `systemctl --user` only, never a system unit, never `sudo`, never as root. A unit you edited is kept as it is and neither loaded nor restarted; a hub you started yourself is left running. The first load names each label and how to stop them: [`vibey acp unload`](cli.md#vibey-acp-unload), or by hand. `false` writes, loads and restarts nothing, and a read that finds no hub runs `vibey hub start` instead (`hub_start_seconds`). Ruled on by the operator on 2026-11-20 as the default grant; a project's `vibey.toml` can turn it off, never on. |
| `install_postgres` | `"ask"` or `"never"` | `"ask"` | `"ask"` offers the PostgreSQL install as an ACP `session/request_permission`, inside the first prompt of a session in a mode that may run (never in `observe`), at most once per process; only its "Install PostgreSQL" option installs, with `sudo -n` (vibey never asks for or types a password: when sudo wants one, run `vibey doctor --install-postgres` yourself). A refusal, a timeout or a cancel once asked installs nothing and says the hub runs degraded. `"never"` never installs. |
| `searxng` | `"ask"` or `"never"` | `"ask"` | `"ask"` offers to download and run the local SearXNG that search asks first ([ADR-0102](../architecture/decisions/0102-local-first-search-and-a-provisioned-searxng.md)) as an ACP `session/request_permission`, after the PostgreSQL step, inside a prompt of a session in a mode that may run (never in `observe`), at most once per process, and only with `auto_services` on; never when your environment names your own SearXNG (`VIBEY_SEARXNG_URL`), one already answers, or vibey installed one before. Only its "Install SearXNG" option pulls the pinned image with podman or docker (never installing a runtime) and loads the unit `<label_prefix>.searxng`, which step 3 then keeps running. `"never"` never offers it, and step 3 then neither loads nor restarts an installed unit and says so once -- but it does not unload it: the service manager still starts it at every login until `vibey searxng uninstall` (or `vibey acp unload`), which stops it for good. `vibey searxng install` installs it from a terminal whatever this says. |
| `services` | list, each of `"hub"`, `"worker"` | `["hub", "worker"]` | The user-level services bootstrap keeps running: `<[supervisor] label_prefix>.hub` runs `vibey serve` in your configuration folder, `<label_prefix>.worker` runs `vibey worker --all-projects` (with `[supervisor] worker_args`), each through `vibey supervisor exec --env-file <[supervisor] env_file>` and the running install's own `vibey`, logging to `<[supervisor] log_dir>/hub.log` and `worker.log`. The worker is loaded only once the environment file sets `VIBEY_PG_URL`. Never the delivery bridge or the state sync. An empty list loads none. |
| `restart` | `"always"` or `"on-failure"` | `"always"` | The service manager's restart policy for those units: `always` is launchd `KeepAlive` true and systemd `Restart=always`. Either way a restart waits `[supervisor] restart_seconds`. On systemd an `always` unit stops being restarted after `[supervisor] start_limit_burst` starts within `start_limit_interval_seconds`; launchd has no such limit and keeps respawning a unit that exits, at most once per `restart_seconds`. |
| `service_workdir` | string | `""` | Where the worker runs (an existing folder in your home folder). Empty means your configuration folder. The hub always runs in your configuration folder, so it reads your own `vibey.toml`. |
| `probe_seconds` | integer, at least 5 | `30` | How often the keep-alive probes the hub and the worker while a session is open (it also probes at the start of every prompt); the least time between two restarts of one unit, and the time a unit just loaded or restarted gets to come up; and how long a keep-alive waits for another window's bootstrap lock. Also the longest the live ledger feed waits between retries while the hub cannot be read. |
| `prompt_probe_seconds` | integer, at least 1 | `10` | The longest a prompt waits for the keep-alive's probe (and a restart it starts) before it goes ahead; the probe itself runs on to its end. |
| `notice_interval_seconds` | integer, at least 60 | `3600` | The keep-alive says a unit's change of state (restarted, could not restart, running again) at most twice within this many seconds; a unit that keeps stopping and starting is then reminded of once per interval. Yours alone: a project's value is ignored. |
| `hub_start_seconds` | integer, at least 1 | `60` | When a read of the hub finds no hub (the live feed, the session log, a prompt) and no unit of the hub is vibey's to restart (the grant is off, no service manager, a failed load, an edited unit, or a hub you started yourself), `vibey acp` runs `vibey hub start` in your configuration folder at most once in this many seconds, on a thread of its own; every read meanwhile is told at once that the hub is away, and a failed start is remembered until the window passes. While the keep-alive owns the hub's unit, such a read only asks the keep-alive to probe. `vibey mcp` is unaffected. |
| `modes` | list, each of `"observe"`, `"drive"`; not empty | `["observe", "drive"]` | The session modes offered. `observe` reads; `drive` also answers non-spending gates and starts, pauses or unwinds work. Narrowed by `[hub] agent_scopes`, never widened. |
| `default_mode` | string, one of `modes` | `"drive"` | The mode a new session starts in. |
| `bootstrap_timeout_seconds` | integer, at least 1 | `120` | The longest one bootstrap step (doctor, connect, services) may take, the longest a session's first prompt waits for them before it goes ahead, the bound on the PostgreSQL readiness check, and on each `launchctl` / `systemctl --user` command. An install command has its own bound, `install_timeout_seconds`. |
| `install_timeout_seconds` | integer, at least 1 | `1800` | The longest one PostgreSQL install command (`brew install`, `apt-get install`, ...) may run once the client allowed the install. It runs in a process group of its own; past the bound the whole group is sent SIGTERM, then SIGKILL after a grace. A command that cannot be stopped that way (a `sudo` run as root) is not waited for and is reported as possibly still running. |
| `permission_timeout_seconds` | integer, at least 1 | `600` | How long a permission request waits for the client. Silence leaves the gate open; it is never consent. |
| `max_gate_prompts_per_turn` | integer, at least 0 | `3` | How many open gates one turn may put to the client, oldest first: each answerable one as a permission request, every other one (spend, deployment opt-in, value, unknown kind, or a gate whose labels could be misread) as a message saying where to answer it. `0` puts none. A gate is put to a session once. |
| `gate_options_max` | integer, 1 to 1000 | `20` | The most options a choice or verdict gate may list and still be offered in the editor. A gate with more is not offered: like a gate whose labels could be misread, it is a message naming its id and saying to answer it on the host (`vibey gates`), since a client shows every option and a wall of them could hide the one you mean. |
| `gate_label_chars_max` | integer, 1 to 10000 | `200` | The longest an option's label may be, after trimming, and its gate still be offered in the editor; a gate with a longer label is refused the same way. |
| `reject_words` | list of strings | `["reject", "decline", "deny", "no", "cancel"]` | A gate option whose whole label, normalised (NFKC) and case-folded, is one of these words is offered as a refusal (`reject_once`), every other as `allow_once`. Picking it still answers the gate with that option. Lower-cased when read; an empty word is refused. |
| `live_poll_seconds` | number, at least 0.2 | `1.0` | How often the live ledger feed polls the hub after a short page, and how long it waits before the first retry of a read that failed; each further failure in a row doubles the wait, up to `probe_seconds`. A full page that advanced is read again at once. Also how often the services step polls the hub it loaded until it answers. |
| `live_message_chars` | integer, at least 40 | `400` | The longest ledger event summary sent as one message (`[<phase>] <kind>: <summary>`); a longer one is cut to this length, ending in `...`. |
| `live_between_turns` | boolean | `true` | Whether ledger events keep streaming between prompt turns. `false` holds the events that arrive between turns and sends them at the start of the next prompt. |
| `cancel_grace_seconds` | number, at least 0 | `2.0` | How long a cancelled turn waits for a hub call already in flight to answer, so its real outcome can be reported; after that the turn ends saying the hub may still apply it, with the request id. |
| `max_message_bytes` | integer, at least 65536 | `16777216` | The longest line the protocol peer accepts; a longer one is refused and the stream goes on. |
| `pending_events_max` | integer, at least 1 | `1000` | How many session events the agent holds while the hub is unreachable (past that the oldest waiting event is dropped, never a session's create, and the client is told once per session; [Sessions are kept](cli.md#sessions-are-kept-load-resume-list-and-close)), and how many ledger events the live feed holds between turns when `live_between_turns = false` (with that many held it reads no more until they are sent, so none is skipped), and how many spend-gate notices one feed remembers having said. |
| `sessions_max` | integer, at least 1 | `1000` | Read by the hub (`vibey serve`): the most ACP sessions it keeps for one principal, over the hub's whole life. A session counts from its first prompt (a `session/new` never prompted costs nothing). The log is append-only, so nothing ever frees a slot: when the cap is hit, a new session is refused (507, E0087), kept sessions are never dropped or changed, and `vibey acp` keeps each new session in its window only and says so once. Raising the cap, or retiring old sessions (only the database owner can, as for the ledger), is the operator's decision; there is no retention rule. |
| `session_events_max` | integer, at least 1 | `100000` | Read by the hub: the most events it keeps in one ACP session's log (a bound on each event's `seq`). When it is hit, an append is refused (507, E0087), the events already kept stay as they were, and `vibey acp` says once that the rest of the session is not kept. |
| `replay_events_max` | integer, 1 to 10000 | `2000` | The most of a session's newest events `session/load` shows again; older ones stay kept and are said once to be skipped. A load reads them in pages of 200, so the bound keeps it inside the hub's per-principal burst of 120 requests. |

```toml
[acp]
modes = ["observe", "drive"]
default_mode = "observe"
services = ["hub", "worker"]
restart = "always"
install_postgres = "ask"
searxng = "ask"
replay_events_max = 2000
# Read by the hub, not the editor:
sessions_max = 1000
session_events_max = 100000
```

## `[queue]` `backend` and `[queue.rabbitmq]` { #queue-backend }

Which transport dispatches jobs. PostgreSQL holds the jobs either way; `rabbitmq`
([ADR-0044](../architecture/decisions/0044-job-queue-port-and-loop-services.md)) adds a
broker that delivers them, and needs an AMQP URL (`VIBEY_BUS_AMQP_URL` or `[bus] amqp_url`;
without one the start fails, [E0126](errors.md#e0126)). `VIBEY_QUEUE_BACKEND` beats the file.

| Field | Type | Default | Allowed |
|---|---|---|---|
| `[queue] backend` | string | `"postgres"` | `postgres` or `rabbitmq` |
| `[queue.rabbitmq] delivery_limit` | integer | `20` | 1 to 1000 |
| `consumer_timeout_seconds` | integer | `21600` | at least 60 |
| `wait_tiers_seconds` | list of integers | `[1, 5, 30, 120, 600, 3600]` | strictly ascending, each at least 1 |
| `reconcile_interval_seconds` | integer | `30` | at least 0 (`0`: every call) |
| `redispatch_after_seconds` | integer | `900` | at least 60 |
| `first_claim_wait_seconds` | number | `2.0` | at least 0 |
| `relay_reclaim_seconds` | integer | `60` | at least 1 |
| `relay_batch` | integer | `100` | 1 to 10000 |
| `relay_flush_batch` | integer | `20` | 1 to 10000 |
| `sweep_batch` | integer | `500` | 1 to 100000 |
| `dead_drain_batch` | integer | `100` | 1 to 10000 |

An unknown `[queue.rabbitmq]` key is refused.

```toml
[queue]
backend = "rabbitmq"
```

## `[queue.priority]` { #queuepriority }

Who besides the operator may move a job to the front of the queue
([ADR-0054](../architecture/decisions/0054-a-bumped-job-runs-next.md),
sub-doctrines 12.h and 12.j). Read from the `vibey.toml` at the root of the
project's own repository — the reviewed file — and never from the current directory
or a path given on the command line.

| Field | Type | Default | Notes |
|---|---|---|---|
| `sources` | list of strings | `[]` | The automations admitted to `vibey queue bump` / `unbump` (and `--priority`), each exactly as it names itself with `--source`. Matched exactly, case included. Each entry must be a non-blank string, may not repeat, and may not be `operator`. |

The **operator** is the account that owns this file (or the repository root, when
there is no file), checked by the process's uid — not a name. A declared source is
admitted only when it also runs as that account: a name is not a credential. Empty —
the default — admits the operator alone: the absence of a grant is refusal (12.f).
Every other request is refused and recorded on the ledger as `JobPriorityRefused`.
Declare a source only for an automation that decides for itself; a source that
relays other people's words (a label anyone may set, an issue comment) admits
everyone who can reach it.

```toml
[queue.priority]
sources = ["storm"]
```

## `[queue.reap]` { #queuereap }

When queued or held work counts as stuck, and what bounds it
([ADR-0056](../architecture/decisions/0056-everything-a-queue-guards-is-reaped-by-measurement.md)).
The same thresholds judge the PostgreSQL job queue and every queue on the broker, so both
backends reap identically. The worker runs the reaper when idle; `vibey queue reap` runs it
on demand ([CLI reference](cli.md#vibey-queue)). Every key must have the type of its
default -- `true` is not a number -- and an unknown key is refused.

| Field | Type | Default | Notes |
|---|---|---|---|
| `enabled` | bool | `true` | Whether the worker runs the reaper's own pass (claimable-work and broker sightings, dead letters) on its own. `vibey queue reap` runs regardless. The lease reap -- `JobRepository.reap()`, in every idle worker iteration -- is not switched off: it is the job queue's crash recovery, and without it every dead worker's job would stay leased forever; its bound, parking a job whose attempts are spent, comes with it. |
| `interval_seconds` | int ≥ 1 | `60` | The most often one worker runs a pass beyond the lease reap. |
| `lease_grace_seconds` | int, 0–86,400 | `0` | How far past `lease_expires_at` a lease may run before it is reaped. The lease is already the heartbeat's bound (renewed every third of it), so the default adds nothing. Condition (a)/(b) on PostgreSQL. |
| `stale_ready_seconds` | int ≥ 1 | `900` | How long ready work may wait with nobody taking it before it is surfaced. On PostgreSQL: how long the oldest job has been claimable and unclaimed, in **every** project, a project with no worker included -- measured from the later of `run_after` (which the lease reap, a gate answer and `vibey recover` move up to now) and its last dependency's success, never from `updated_at`, which a bump writes. On the broker: the head message's age on a queue with no consumer. Condition (d). A message without a `timestamp` property, and any message on a quorum queue (which reports no head timestamp), is not measured and never reported as old; the pass notes it instead. |
| `dead_letter_min_depth` | int ≥ 1 | `1` | Dead letters on a dead-letter queue before it is acted on. Condition (e). |
| `dead_letter_peek_limit` | int, 1–1,000 | `100` | The most **new** dead letters one pass parks off one queue. A read returns each message to its place and the reaper removes none, so the parked ones stay at the head: the read reaches past them (at most 10,000 in all) to the next unparked. Any still beyond it are counted and surfaced; the count is part of the sighting, so its growth is recorded again. |
| `owned_queue_pattern` | regex | `^vibey\.` | Queues vibey owns. Only an owned dead-letter queue's messages are parked, only owned queues get the policies below, and a dead letter is replayed only into an owned queue; every other queue on the broker -- Plane's Celery queues -- is measured and surfaced, never touched. Refused: a pattern that matches every name (`''`, `.*`) or owns a known foreign one (`celery`, `celery.pidbox`, `amq.gen-…`). |
| `dead_letter_queue_pattern` | regex | `(\.dlq\|\.dead)$` | Which queues are dead-letter queues: the bus port's `<queue>.dlq` and ADR-0044's `vibey.jobs.dead` / `vibey.runs.<engine>.dead`. Refused: a pattern that matches every name. |
| `policy_name` | string | `vibey-reap` | The broker policies the reaper reconciles onto owned queues: `<name>` for quorum queues (`consumer-timeout`, `delivery-limit`) and `<name>-classic` for classic queues (`consumer-timeout` alone -- on RabbitMQ 4.3 a policy holding `delivery-limit` does not attach to a classic queue at all), and `<name>-dead` for quorum dead-letter queues (`consumer-timeout` alone, one priority higher): a policy's limit overrides a queue's own `-1`, and would delete what a dead-letter queue could not hand on. Each is read back, and verified only when every owned queue reports carrying it. |
| `policy_priority` | int ≥ 0 | `0` | Those policies' priority, against any other policy matching the same queues. An owned queue carrying another policy is reported, and the pass is not verified. |
| `consumer_timeout_seconds` | int ≥ 7,200 | `21600` | The policy's `consumer-timeout`: how long a consumer may hold a delivery from an owned queue before the broker closes its channel and requeues. Six hours: at least the longest job lease (two hours for BUILD), with room. Condition (a). The broker-wide value for everything else is the chart's `surfaces.rabbitmq.consumerTimeoutMs`. |
| `delivery_limit` | int ≥ 1 | `20` | The policy's `delivery-limit`: deliveries of one message on an owned **quorum** queue before the broker dead-letters it (condition (c)). Twenty, not three, because a draining worker's requeues count too (ADR-0044 §11). Only the quorum policy carries it. A requeue counts when it is a `basic.reject` or a closed channel; from RabbitMQ 4.3 a `basic.nack` requeue does not. |

A reap is a gate a number crossed, never a judgement (12.d): every verdict is recorded as
a `QueueReaped` ledger event with the object, the condition, the measured value, the
threshold and the action. A surfaced condition is recorded once for the whole fleet -- the ledger holds it open until a pass that read its source whole no longer sees it and records it `cleared` -- and a broker sighting is recorded `untrusted`, since the broker's names are not vibey's words. What each condition does is set out in ADR-0056: an expired
lease is requeued while attempts remain and parked with a `delivery_exhausted` gate once
they are spent; a dead letter on an owned queue becomes a parked `bus.dead_letter` job and
a `bus_dead_lettered` gate, and is never deleted.

```toml
[queue.reap]
stale_ready_seconds = 600
dead_letter_peek_limit = 200
```

## `[queue.defect]` { #queuedefect }

When an exhausted job is a defect rather than bad luck. A job that burns its last attempt
parks on a gate (ADR-0024), and that gate -- `attempts_exhausted` from the worker,
`escalation_exhausted` from build.implement's effort ladder -- offers more attempts. When
the job's last `identical_failures` failures were all the same failure, more attempts
cannot change the outcome, so the worker raises a **`defect`** gate instead, which offers
none.

The worker raises it as soon as the failures match, with attempts still left, so no more are
paid for.

Every failed run of a handler is recorded as a `JobFailed` ledger event (withheld from
publication) with its **signature**: the failure's class and its detail with ids,
timestamps, durations, addresses, temporary paths and attempt counters normalized away,
hashed (`domain/engine/services/defect.py`). The defect gate names the signature and how many attempts
shared it, and is answered `--choice requeue` -- run it again once a fix has landed; it
parks on a new defect gate at once if it fails the same way, and goes on within its
remaining attempts if the failure changed -- or `--choice abandon`, which cancels the job
when the answer lands (work that depends on it will not run). Varied failures keep the
grant. History that cannot be read keeps the grant too, and is said at warning.

Read like [`[queue.reap]`](#queuereap): from `./vibey.toml` by `build_app`, or from the
environment alone (`VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES`) in a pod with none.

| Field | Type | Default | Notes |
|---|---|---|---|
| `identical_failures` | int: `0`, or ≥ 2 | `3` | How many of the most recent failures must share one signature. Two could be a coincidence; three is a pattern. `0` switches the check off and every exhaustion offers its grant; `1` would call every failure a defect, so it is refused. An unknown key is refused. |

```toml
[queue.defect]
identical_failures = 4
```

## `[build]` shared files { #buildshared }

Every item is built on the walking skeleton, and two items planning the same file are built
one after the other, so they do not conflict at merge. A file that everything adds a line to
(routes, mocks, a migration list) would put the whole plan in one line, so it chains nothing:

| Key | Type | Default | Meaning |
|---|---|---|---|
| `shared_file_items` | integer, at least 1 | `3` | A file more than this many items plan is shared and chains none of them. |
| `shared_files` | list of glob patterns | `[]` | Files that never chain items, however few plan them. `*` also matches `/`. |

A merge that does conflict is repaired by the usual integration repair.

## `[build]` gate re-runs { #buildgatereruns }

Some tests fail now and then for reasons the change did not cause. Before a repair is paid
for, a gate that failed after a merge gets one more run:

| Key | Type | Default | Meaning |
|---|---|---|---|
| `rerun_failed_gates` | boolean | `true` | A gate that fails after a merge is run once more before a repair. A pass is recorded as flaky, with the first failure, in the gate's evidence. A timeout is not re-run. |

## `[build.slicing]` { #buildslicing }

How `build.decompose` groups a large plan into the four CDD layers -- stories, epics, phases,
project -- before any of it runs ([ADR-0092](../architecture/decisions/0092-large-tasks-are-sliced-into-the-cdd-layers-before-they-run.md)).
A plan of at most `max_children` items stays stories only. A larger one is grouped into epics,
more than `max_children` epics into phases, and so on, never past four layers. A group says
where an item sits, not when it runs: items wait only for their own dependencies. The
`plan_review` gate shows how many items there are and the longest chain of them.

Copied into the project's stored config by `vibey new` and read when the plan is made.

| Field | Type | Default | Notes |
|---|---|---|---|
| `max_children` | integer, at least 2 | `8` | The most children one group holds. Lower slices finer; higher keeps a plan flatter. Neither changes what may run at once. A boolean, a string, or anything below 2 is refused at load, as is an unknown key in `[build.slicing]` or an unknown table under `[build]`. |

```toml
[build.slicing]
max_children = 6
```

## `[media]` { #media }

How the optional visual stage generates the images, audio and video its media manifest asks for
(plan section 14, [ADR-0042](../architecture/decisions/0042-sovereign-self-hosted-defaults-and-declared-paid-relays.md),
sub-doctrine 8.b). Copied into the project's stored config by `vibey new` and read by the
`visual.media.*` jobs: one `prompt` job per manifest entry, then `generate`, `poll` and `preview`, and once every asset has settled one `review` job for the gallery (see [`[visual]`](#visual)).

The sovereign default is the built-in `placeholder` provider: a deterministic, labelled SVG drawn
locally with no model and no network. It is always present, free, and needs no declaration; a
project with no `[media]` table still has a provider. A self-hosted model server, or a paid host,
is declared under `[media.providers.<id>]` and spoken to over the vibey media protocol v1
(`GET /v1/health`, `POST /v1/generate` with an `Idempotency-Key` header,
`GET /v1/operations/{id}`, `GET /v1/operations/{id}/artifact`). Paid providers are declared-only
relays: never a default, never run without the declarations below, and every dollar one spends is
reserved against the cycle cap before it is submitted.

| Field | Type | Default | Notes |
|---|---|---|---|
| `mode` | string | `"local_first"` | The only mode. A free local provider is preferred; hosted ones are a fallback. |
| `generate` | boolean | `true` | Turns the per-asset generation jobs on. The visual stage is itself an opt-in the person made. |
| `allow_external` | boolean | `false` | The explicit external-media consent. A provider with `external = true` is ineligible without it. |
| `max_cost_per_unit` | number or absent | absent | A ceiling: a provider that costs more per asset is ineligible. |
| `poll_seconds` | integer | `30` | How long a poll job waits before asking a long-running operation again. |

`[media.providers.placeholder]` takes `weight` and nothing else. Any other provider takes:

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | required | An `http://` address on loopback or the LAN, or `https://` for a hosted one. Never followed through a redirect. |
| `weight` | integer, at least 1 | `1` | Its share of the smooth weighted round robin within a modality. |
| `modalities` | list of `image`, `audio`, `video` | `["image"]` | What it can generate. Each modality has its own persisted cursor. |
| `output_formats` | list of strings | the provider's own | Eligible only when it can produce the format the asset asks for. |
| `external` | boolean | `false` | `true` for a hosted provider: it needs `allow_external` and an `https://` url. |
| `declared_paid` | boolean | `false` | A human's declaration that it costs money. Required whenever `cost_per_unit` is above zero. |
| `cost_per_unit` | number, at least 0 | `0` | Dollars per generated asset: the amount reserved before submission. |
| `region`, `retention_policy`, `safety_policy` | strings | empty | Recorded with the asset as evidence. |
| `long_running` | boolean | `true` | Whether an operation may outlive one request. |
| `reference_input_limit` | integer | `0` | How many reference images it accepts. |
| `token_env` | string | none | The name of an environment variable holding the bearer token. It must be exactly `VIBEY_MEDIA_<ID>_TOKEN` (the provider id upper-cased, `-` as `_`), so a repository file cannot name any other variable of your environment and you opt in per provider by setting that one; it is only sent over `https://` or to a loopback address, and a url carrying credentials is refused. Read when a request is made; never stored, logged or written to the project. |

Moderation is the vibey side of the boundary: every artifact is checked for being non-empty,
within the size ceiling, what its format says it is (magic bytes), and, for SVG, well-formed XML
with no doctype, entity, processing instruction, comment or CDATA, no script, event handler, foreign object, or reference outside itself
(checked on the parsed tree, not the raw bytes), whatever the provider claims. A blocked asset is recorded and never written to disk.
A paid provider with no cap set parks the job on the `budget_exhausted` gate; a hosted or paid
provider that is the only candidate and is not declared parks it on `media_provider_needed`.
Nothing blocks a worker on either.

```toml
[media]
allow_external = false

[media.providers.studio]          # a self-hosted model server on the LAN
url = "http://192.168.1.20:9000"
modalities = ["image", "audio"]
output_formats = ["png", "mp3"]
```

## `[visual]` { #visual }

How a person reviews the assets the visual stage generated (plan section 14.4). Copied into the
project's stored config by `vibey new` and read by the `visual.media.review` and
`visual.media.regenerate` jobs and by the visual-ready guard. A review is a parked job and a
`visual_asset_review` gate, never a worker waiting: the gate lists every asset of the round and
the answer decides them.

```bash
vibey gates answer <gate-id> --raw '{"assets": {"home.hero": {"decision": "accept"}}}'
vibey gates answer <gate-id> --raw '{"accept_all": true}'
vibey gates answer <gate-id> --raw '{"assets": {"home.hero": {"decision": "regenerate", "feedback": "warmer light"}}}'
vibey gates answer <gate-id> --raw '{"direction": "reject", "feedback": "this is not the brand"}'
```

`accept`, `waive` and `regenerate` are the per-asset decisions; a regeneration needs feedback. An
asset the answer leaves out is asked about again on a new gate that lists only what is left, and
an answer with an unknown asset or word is refused whole. Rejecting the direction ignores any
per-asset decision, records `VisualDirectionRejected` on the ledger and takes the guarded
`VISUAL_DESIGN -> DESIGN` edge into the next cycle, where the design interview runs again.
A decision is an immutable file beside the revision it is about
(`.vibey/runs/<cycle>/visual/review/<asset-id>/<revision>.json`); a regeneration is a new revision,
its prompt is the manifest's prompt plus the feedback on every earlier revision, and it passes the
same spend gate and cap as the first.

| Field | Type | Default | Notes |
|---|---|---|---|
| `max_regenerations` | integer, at least 0 | `3` | How many times one asset may be regenerated. `0` turns regeneration off. A review asking for more is asked again. |
| `max_feedback_chars` | integer, at least 1 | `2000` | The most feedback text kept per decision and folded into a regenerated prompt; the newest feedback wins. |
| `require_assets_accepted` | boolean | `true` | `vibey visual accept` needs every manifest asset accepted or waived at its newest revision. It never applies when `[media] generate` is `false`, and `vibey visual waive` never asks for it. |

```toml
[visual]
max_regenerations = 2
```

## `[design.research]` { #designresearch }

What a DESIGN research job does when its provider can obtain no evidence. After the
interview, DESIGN queues one `design.research` job per topic (`prior-art`, `libraries`,
`api-docs`), and synthesis waits for all of them. The sovereign provider's model has no web
access of its own: it summarises reading the operator supplied in `VIBEY_EVIDENCE_DIR`, or,
with none, vibey searches and quotes what it finds ([local first](cli.md#local-first-search):
the local SearXNG, Brave only as a backup); with neither it refuses rather than invent a source ([ADR-0027](../architecture/decisions/0027-sovereign-design-provider.md)).
Refusing to fabricate is not negotiable (sub-doctrine 10.f); this key only decides what
happens next.

- **`gate`** (the default). The job parks on a `research_evidence` gate that names the file
  to supply, and DESIGN waits for a person. This is the behaviour before the key existed.
- **`record_gap`**. The topic is recorded as **not researched**, and DESIGN proceeds without
  a person. Nothing is invented: the job writes a `ResearchGapRecorded` ledger event
  (trusted; `topic`, `reason`, `cycle` -- no source, no content) and succeeds. Synthesis
  reads the cycle's gaps from the ledger -- not from the model -- into the spec, and the
  published `spec.md` ends with a **Research not performed** section naming each topic and
  why; `open-items.md` lists them too, so REVIEW and a person see the gap rather than a
  silence. The synthesizer is told a gap means no findings exist for that topic.

Either way, evidence that exists is used. And evidence the operator supplied that cannot
be attributed -- a file with no `source:` first line, or an empty body -- still parks for a
person under `record_gap`: that is a mistake to fix, and recording it as "not researched"
would silently set the operator's material aside.

Read like [`[queue.defect]`](#queuedefect): from `./vibey.toml` by `build_app`, or from the
environment alone (`VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE`), which beats the file when set.
`vibey new` also copies `[design]`, this table included, into the project's record, but the
research handler reads the process's policy, not the copy. `vibey worker
--auto-record-research-gaps` (and `--autonomous`, which includes it) opts one worker in by
setting the variable. The triaged-delivery bridge opts its worker in with
`--record-research-gaps` (`VIBEY_TRIAGED_DELIVERY_RECORD_RESEARCH_GAPS=1`); it is off by default
there too.

| Field | Type | Default | Notes |
|---|---|---|---|
| `on_unavailable` | string: `gate` or `record_gap` | `gate` | Exactly one of the two, lower case. Any other value -- a typo, `true`, another case -- is refused at load, so a malformed policy can never read as `record_gap`, nor silently as the default. An unknown key in `[design.research]`, or an unknown table under `[design]`, is refused. |

```toml
[design.research]
on_unavailable = "record_gap"
```

## `[design.corpus]` { #designcorpus }

A local, offline copy of Wikipedia that a DESIGN research job reads
([ADR-0141](../architecture/decisions/0141-design-reads-a-local-encyclopaedia-in-shadow.md)).
In `shadow` mode the job records a cited packet on the ledger and changes nothing else: no
prompt is built from it, and the research outcome is what it would have been. There is no mode
that feeds the packet to a model yet. Read like [`[design.research]`](#designresearch), from
the worker's `./vibey.toml`.

| Field | Type | Default | Notes |
|---|---|---|---|
| `mode` | `off` or `shadow` | `off` | Any other value is refused at load. |
| `index` | string | `""` | The file `vibey corpus build` wrote. Empty means `corpus/wikipedia.sqlite3` in vibey's state folder. |
| `max_passages` | integer, 1 to 20 | `5` | At most one passage per article. |
| `budget_chars` | integer, 500 to 64000 | `8000` | Characters of article text in one packet. |
| `disk_headroom` | number, at least 1 | `4.0` | `corpus build` and `corpus refresh` require this many times the dump file's size to be free before writing. An estimate for a `.bz2` dump, not a measurement. |
| `disk_reserve_bytes` | integer, 0 or more | `1073741824` | Space that must still be free after that. |

```toml
[design.corpus]
mode = "shadow"
```

To get a corpus, download a dump yourself (vibey downloads nothing) and index it. Simple
English Wikipedia is the small one to try first:

```bash
curl -fLO https://dumps.wikimedia.org/simplewiki/latest/simplewiki-latest-pages-articles.xml.bz2
vibey corpus build simplewiki-latest-pages-articles.xml.bz2 --dump-date YYYY-MM-DD
vibey corpus query "device authorization"
```

A later dump is brought in with `vibey corpus refresh`, which records the change in the
ledger ([CLI](cli.md#vibey-corpus)). Nothing schedules it. Recorded refreshes and packet
latencies show in `vibey measure show --kind corpus`.

Wikipedia text is under CC BY-SA 4.0: whoever quotes it must credit the page and share changes
under the same licence, and every passage in a packet says so. Grokipedia is not supported: its
terms have not been shown to allow copying.

## Concurrent local runs: `[local_models]` in `.vibey-gh.toml` { #local_models }

How many runs of one local model run at once on a device is not a `vibey.toml` key. It
is declared once per repository in `.vibey-gh.toml` `[local_models] concurrent_runs`,
and checked against **that device's own calibration evidence**
([ADR-0058](../architecture/decisions/0058-concurrent-local-runs-are-measured-per-device.md),
sub-doctrines 8.c and 8.j). The default, `1`, is 8.c as written and needs no evidence.
`"measured"` takes what the device's evidence supports. A number above one runs only if
the device measured that number inside every bound. Missing or stale evidence (another
runner version, model digest, memory or context window) means one, and a calibration is
requested. The storm runner reads the answer from `vibey-gh slots allowed`, and the queue
runs one lane at a time until it says more. Every key, the bounds and the calibration
are documented in the vibey-gh
[configuration reference](https://github.com/the-vibey-project/vibey/blob/main/docs/gh/configuration.md#local_models-and-vibey-gh-slots).

```toml
# .vibey-gh.toml
[local_models]
concurrent_runs = "measured"
model = "gpt-oss:20b"
context_window = 65536
```

## Operational surfaces (sovereign defaults, declared-only paid relays) { #operational-surfaces-sovereign-defaults-declared-only-paid-relays }

Each table is optional: an omitted table (or an omitted key) leaves the
surface's adapter on its in-memory default. The default [transport](#surfaces) is still `queue`,
so vibey needs a RabbitMQ AMQP URL unless `VIBEY_SURFACES_TRANSPORT=direct`. A real endpoint declares a self-hosted sovereign service
(or a paid relay). `parse_config` validates all twelve surface tables (`[tracker]`, `[docs]`,
`[secrets]`, `[files]`, `[email]`, `[sms]`, `[messaging]`, `[config_store]`, `[cache]`,
`[bus]`, `[blob]`, `[siem]`) and `[surfaces]` into `VibeyConfig`. `bootstrap.build_app` reads
them from `./vibey.toml`, or from the [environment](#operational-surface-environment-variable-overlay)
alone when there is no file, and wires the concrete adapter only when every required key for that
surface is present, otherwise the in-memory default. A file `build_app` skips
([how the whole file is parsed](#how-the-whole-file-is-parsed)) configures no surface.

## `[tracker]` (sovereign default: Plane)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the Plane instance, e.g. `https://plane.example.com`. |
| `token` | string | unset | API token (`X-API-Key`, or Bearer for OAuth). |
| `workspace_slug` | string | unset | Workspace slug from the Plane URL, e.g. `my-team`. Required with `project_id`: Plane's work-item routes are workspace-scoped (`/api/v1/workspaces/{workspace_slug}/projects/{project_id}/work-items/`). |
| `project_id` | string | unset | Plane project UUID. Required with `workspace_slug`. |

```toml
[tracker]
url = "https://plane.example.com"
token = "REPLACE_ME"
workspace_slug = "my-team"
project_id = "REPLACE_ME"
```

## `[docs]` (sovereign default: BookStack)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the BookStack instance. |
| `token_id` | string | unset | API token ID (`Token <id>:<secret>` auth). |
| `token_secret` | string | unset | API token secret. |
| `book_id` | integer | unset | Book pages are created under. Must be an integer, never a boolean. |

```toml
[docs]
url = "https://bookstack.example.com"
token_id = "REPLACE_ME"
token_secret = "REPLACE_ME"
book_id = 1
```

## `[secrets]` (sovereign default: OpenBao)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the OpenBao instance, e.g. `http://localhost:8200`. |
| `token` | string | unset | OpenBao root or service token (`X-Vault-Token`). |
| `required` | list of strings | `[]` | The secret keys a project's work needs. The startup preflight's information probe reports the ones the manager does not hold. Every entry must be non-empty. No environment override. |

```toml
[secrets]
url = "http://localhost:8200"
token = "REPLACE_ME"
required = ["forge-token"]
```

## `[files]` (sovereign default: Nextcloud)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the Nextcloud instance (WebDAV). |
| `user` | string | unset | WebDAV username. |
| `password` | string | unset | WebDAV password or app token. |

```toml
[files]
url = "https://nextcloud.example.com"
user = "vibey"
password = "REPLACE_ME"
```

## `[email]` (sovereign default: Forward Email)

| Field | Type | Default | Notes |
|---|---|---|---|
| `smtp_host` | string | unset | SMTP relay host. |
| `smtp_port` | integer | unset | `587` for STARTTLS submission, `465` for implicit TLS (`SMTP_SSL`). Must be an integer, never a boolean. |
| `username` | string | unset | SMTP username (also the default sender). |
| `password` | string | unset | SMTP password. Login and STARTTLS are skipped without it. |
| `from_email` | string | unset | Sender address; defaults to `username`, then `vibey@localhost`. |

```toml
[email]
smtp_host = "smtp.example.com"
smtp_port = 587
username = "vibey@example.com"
password = "REPLACE_ME"
from_email = "vibey@example.com"
```

## `[sms]` (gateway: Kannel; handsets: Fossify Messages)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the Kannel smsbox instance (`/cgi-bin/sendsms`). |
| `username` | string | unset | Kannel sendsms username. |
| `password` | string | unset | Kannel sendsms password. |
| `sender` | string | unset | Sender phone number or alphanumeric origin. |

```toml
[sms]
url = "http://localhost:13013"
username = "vibey"
password = "REPLACE_ME"
sender = "+15550100"
```

## `[messaging]` (sovereign default: Matrix) { #messaging }

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the Matrix homeserver. |
| `token` | string | unset | Access token (Bearer). |
| `room_id` | string | unset | Default room, e.g. `!room:example.org`. |

```toml
[messaging]
url = "https://matrix.example.org"
token = "REPLACE_ME"
room_id = "!room:example.org"
```

## `[config_store]` (sovereign default: Infisical)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the Infisical instance. |
| `token` | string | unset | API access token (Bearer) or machine identity token. |
| `project_id` | string | unset | Infisical project ID. |
| `environment` | string | `"dev"` | Environment slug secrets are read from and written to. |

```toml
[config_store]
url = "https://infisical.example.com"
token = "REPLACE_ME"
project_id = "REPLACE_ME"
environment = "dev"
```

## `[cache]` (sovereign default: Valkey)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Connection URL of a Valkey (or Redis-protocol) server, e.g. `redis://localhost:6379/0`. |

```toml
[cache]
url = "redis://localhost:6379/0"
```

## `[bus]` (sovereign default: RabbitMQ)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Base URL of the RabbitMQ Management API, e.g. `http://localhost:15672`. It must not carry credentials (`http://user:pw@host` is refused): they go in `username` and `password`, and are never quoted in an error. |
| `username` | string | unset | RabbitMQ management username. |
| `password` | string | unset | RabbitMQ management password. |
| `amqp_url` | string | unset | The broker's AMQP URL, as distinct from `url` (the management HTTP API). `VIBEY_BUS_AMQP_URL` beats it. |
| `prefix` | string | `"vibey"` | Prefixes every exchange and queue vibey declares, so they stay apart from another application's on a shared broker. `VIBEY_BUS_PREFIX` beats it. |
| `vhost` | string | `/` | The vhost the bus declares its queues in and the queue reaper reads ([`[queue.reap]`](#queuereap)). |
| `mode` | `auto`, `singleton`, `multiplexer`, or `hybrid` | `auto` | Dispatch policy. `auto` uses the durable per-machine benchmark winner and falls back to singleton when no valid result exists. No environment variable sets it. |
| `hybrid_concurrency` | positive integer | `4` | Maximum concurrent bus operations in hybrid mode. `true` is refused. No environment variable sets it. |

```toml
[bus]
url = "http://localhost:15672"
username = "vibey"
password = "REPLACE_ME"
vhost = "/"
mode = "auto"
hybrid_concurrency = 4
```

The bus port consumes at most once: its `consume` acknowledges on take, so no delivery is
ever held -- and one whose consumer dies after `consume` returns is lost. The job queue's
transport is ADR-0044's AMQP client, not this port.

All bus-backed surfaces follow ADR-0074: singleton is the serial path, multiplexer permits
concurrent operations, and hybrid bounds concurrency. The benchmark and winner are per surface
and per machine; `mode` remains an explicit override when an operator needs one.

## `[blob]` (sovereign default: Garage, S3 API)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Garage S3 endpoint URL, e.g. `http://localhost:3900`. |
| `access_key` | string | unset | S3 API access key ID. |
| `secret_key` | string | unset | S3 API secret access key. |
| `region` | string | `"us-east-1"` | S3 signing region (must match server configuration). |

```toml
[blob]
url = "http://localhost:3900"
access_key = "REPLACE_ME"
secret_key = "REPLACE_ME"
region = "us-east-1"
```

## `[siem]` (sovereign default: Wazuh Indexer)

| Field | Type | Default | Notes |
|---|---|---|---|
| `url` | string | unset | Wazuh indexer REST endpoint, e.g. `http://localhost:9200`. |
| `username` | string | unset | Indexer username for Basic auth (omitted when security is disabled). |
| `password` | string | unset | Indexer password. |
| `index` | string | `"vibey-audit"` | Target audit index name. |

```toml
[siem]
url = "http://localhost:9200"
username = "vibey"
password = "REPLACE_ME"
index = "vibey-audit"
```

## `[surfaces]` { #surfaces }

Settings every sovereign surface adapter shares.

| Field | Type | Default | Notes |
|---|---|---|---|
| `adapter_timeout_seconds` | integer, 1 to 600 | `10` | The bound on each blocking network call a surface adapter makes, so a server that accepts the connection and never answers cannot hang its caller for ever (doctrine 10). `build_app` passes it to every surface adapter as its `timeout`, from `./vibey.toml` or `VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS`, which overrides the file. A value outside 1 to 600, or one that is not an integer, is refused. It also must not exceed `operation_timeout_seconds`. |

The keys below configure the queued surface lanes (`vibey surface serve`) and their
callers. `transport` is `queue` by default (sub-doctrine 8.f): each surface is reached through
its lane, so vibey needs an AMQP URL (`VIBEY_BUS_AMQP_URL` or `[bus] amqp_url`) and running lanes
(`vibey surface serve --all`, or the chart's). Without a URL, every command that opens the
application fails at start with `SurfaceTransportNotConfigured`; a surface call with no lane
running fails with `SurfaceLaneUnavailable`. `direct` is kept for unit tests and deployments
without a bus, logs that 8.f is not held, and is set with `VIBEY_SURFACES_TRANSPORT=direct`;
the lane keys then have nothing to act on. The number of lanes per surface and the write prefetch are
deliberately not keys: both are 1.

| Field | Type | Default | Allowed |
|---|---|---|---|
| `transport` | string | `"queue"` | `queue` or `direct` |
| `read_timeout_seconds` | integer | `5` | 1 to 300 |
| `write_timeout_seconds` | integer | `30` | 1 to 3600 |
| `operation_timeout_seconds` | integer | `60` | 1 to 3600; not below `adapter_timeout_seconds` |
| `send_start_by_seconds` | integer | `86400` | 60 to 2592000 |
| `sends_await_outcome` | boolean | `false` | |
| `delivery_limit` | integer | `5` | 1 to 100 |
| `consumer_timeout_seconds` | integer | `900` | at least 60, and at least `operation_timeout_seconds` x (retries + 1) + the sum of `retry_backoff_seconds` + 60 |
| `retry_backoff_seconds` | list of integers | `[1, 5, 30]` | up to 10 entries, each 0 to 3600 |
| `read_prefetch` | integer | `64` | 1 to 1024 |
| `read_max_length` | integer | `10000` | at least 1 |
| `write_max_length` | integer | `100000` | at least 1 |
| `inline_max_bytes` | integer | `8388608` | 1024 to 15728640 |
| `reconcile_interval_seconds` | integer | `30` | at least 1 |
| `dead_drain_batch` | integer | `100` | 1 to 10000 |
| `standby_poll_seconds` | integer | `5` | at least 1 |
| `lane_retune_seconds` | integer | `60` | at least 1; how often a lane retunes its read concurrency from measured latency |
| `drain_grace_seconds` | integer | `30` | at least 0 |

`[surfaces.cache]`, the in-process memo in front of the cache surface:

| Field | Type | Default | Allowed |
|---|---|---|---|
| `memo` | boolean | `true` | |
| `memo_max_entries` | integer | `10000` | 0 to 1000000; 0 disables the memo |
| `memo_max_value_bytes` | integer | `65536` | at least 0 |

```toml
[surfaces]
adapter_timeout_seconds = 30
```

## Skills context (project config record — not a `vibey.toml` table) { #skills_context }

`VibeyConfig` has no `skills_context` field; a `[skills_context]` table in
`vibey.toml` is silently ignored by `parse_config`. The values live in the
project's stored config record and are written by
`vibey new --skills-context-mode` / `--skills-context-budget` (only when the
mode is not `off`; see the [CLI reference](cli.md#vibey-new-name)) or by the
operator's `spec.skillsContext` object (copied verbatim).
`compiler_from_config` (`infrastructure/engine/services/vibey_skills_context_compiler.py`) reads them when
`bootstrap.build_full_worker` builds the worker ([ADR-0031](../architecture/decisions/0031-skills-context-packets-over-a-process-boundary.md)).

| Field | Type | Default | Notes |
|---|---|---|---|
| `mode` | string | `"off"` | `off`, `shadow` (measure only, never changes prompts), or `inject` (append successful packets to BUILD prompts). Any other value raises when the worker is built. |
| `budget` | integer | `6000` | Token budget for retrieval, 1,000–32,000 (enforced by the `vibey new` flag, the operator CRD, and `VibeySkillsContextCompiler`). |
| `timeout_seconds` | number | `120.0` | Skills compile timeout; must be positive. Settable only through `spec.skillsContext`. |
| `kill_grace_seconds` | number | `5.0` | How long a timed-out compile's process reap may take before it is abandoned (`DEFAULT_KILL_GRACE_SECONDS` in `infrastructure/engine/services/process_reaper.py`). Must be a number (the CRD also requires it above 0). Read by `compiler_from_config`; settable only through `spec.skillsContext`. |
| `command` | array of non-empty strings | unset (`<python> -m vibey_skills.cli`) | Override for the `vibey-skills` command. Read by `compiler_from_config` but not declared in the `VibeyProject` CRD schema, so neither creation path sets it today. |
| `index_path` | string | `.vibey/skills-context/index` under the repo | Path to the skills index; relative paths resolve under the repo. Read by `compiler_from_config` but not declared in the CRD schema, so neither creation path sets it today. |

## Automated review checks (project config record — not a `vibey.toml` table) { #review }

`VibeyConfig` has no `review` field; a `[review]` table in `vibey.toml` is
silently ignored by `parse_config` and never copied to the project. The values live in the project's stored config record under a
`review` object, and `SubprocessAutomatedReviewRunner.from_config`
(`infrastructure/engine/services/subprocess_automated_review_runner.py`) reads them when
`bootstrap.build_full_worker` builds the worker. They are the commands
`review.demo` shells out to: a non-zero exit becomes a `Severity.HIGH`
`security` finding or a `Severity.MEDIUM` `code_review` finding, which sends
REVIEW back to BUILD.

Neither `vibey new` nor the operator's `VibeyProject` spec writes this object
today, the same way `skills_context.command` and `skills_context.index_path`
are read but never written; the record is written directly. Until one of them
does, an unconfigured project runs REVIEW's code-review check and no security
check at all — which is what the empty `security_commands` default states
plainly, rather than running a scan that inspects nothing and reports success.
vibey's own bandit run (the two scoped invocations in the `gates` job) is enforced for real as gate 6 of
`ci.yml`, on every pull request into `develop` or `main`, independently of this.

| Field | Type | Default | Notes |
|---|---|---|---|
| `security_commands` | array of arrays of non-empty strings | `[]` (no security check runs) | Security checks. There is deliberately no default: any baked-in command names both a tool and a layout, and `bandit -q -r <path that does not exist>` exits 0 — a wrong default reports a passing security check that examined zero files. Configure this to get one. |
| `code_review_commands` | array of arrays of non-empty strings | `[["ruff", "check", ".", "--exclude", ".vibey", "--exclude", ".claudeloop", "--exclude", ".codexloop"]]` | Code-review checks. The default excludes vibey's own machinery inside the repo — worktrees under `.vibey/` and the engines' state dirs — which are not the product. The checks run in BUILD's integration worktree. When the key is left unset, the default reads only the Python files the build changed, each in the directory of the `[gates]` runner that owns it. An explicit `[]` disables the check. |

A malformed `review` object (not an object, a command list that is not a list
of non-empty string arrays) raises when the worker is built, rather than
silently running nothing.

## `[gates]` { #gates }

`SubprocessGateRunner.from_config` (`infrastructure/engine/services/subprocess_gate_runner.py`) reads the
record's `gates` object when `bootstrap.build_full_worker` builds the worker. One
runner runs build.verify's gates, build.integrate's gates and REVIEW's automated
checks. Declare it in `vibey.toml`'s `[gates]` table, which `vibey new` copies into the
record, or in the `VibeyProject` spec's `gates` object; do not edit the record's JSON
by hand (sub-doctrines 12.c and 12.h).

| Field | Type | Default | Notes |
|---|---|---|---|
| `timeout_seconds` | number | `1800` | Per command; one that overruns is killed and fails as exit 124. Must be finite and positive. |
| `kill_grace_seconds` | number | `5` | How long a killed command's reap may take before it is abandoned and logged. |
| `log_keep` | whole number, at least 1 | `200` | How many failed gates' whole output is kept, newest first. A gate that fails writes its output to `$XDG_STATE_HOME/vibey/gate-logs` (else `~/.local/state/vibey/gate-logs`), one file per command and directory, mode `0600`, and the repair is given that path. It is raw output: it holds whatever the gate printed. A folder that is itself a symbolic link is not written to. |
| `log_max_bytes` | whole number, at least 1 | `5000000` | The most one failed gate's log holds. A longer output keeps its end, where a test runner says what failed, under a line saying how many bytes were cut. |
| `exclusive` | list of commands | `[]` | Gate commands that must not overlap, such as a suite that uses one shared emulator. A command that starts with an entry's words holds that entry's file lock while it runs, so parallel lanes, other workers and other projects on this machine take turns. Waiting does not count against `timeout_seconds`; a wait of eight timeouts fails the job. Name the command every run that shares the resource starts with. It does not cover commands an engine session runs itself while it implements. |
| `reconcile` | list of commands | `[]` | Run on the integration branch after each work item is merged, before its checks; what they change is committed with the merge. For what only the merged result can get wrong, such as two migration heads. Each must exit zero when there is nothing to do: `["sh -c 'test $(alembic heads \| wc -l) -le 1 \|\| alembic merge heads -m join'"]`. |
| `generated` | list of path patterns | `[]` | Files a `reconcile` command generates, such as `"api/openapi.json"` or `"app/src/api/*.ts"` (`*` also matches `/`). A merge conflicting only in these is finished and regenerated, with no repair session. Needs `reconcile`. |
| `isolate_python_env` | bool | `true` | `false` passes vibey's own Python environment (`VIRTUAL_ENV`, `PYTHONPATH`, its venv on `PATH`) to gates that rely on tools installed beside vibey. |
| `env_allow` | array of strings | `[]` | Environment variables a gate command may receive beyond the system basics listed under [`engine_environment`](#engine_environment). A trailing `*` names a prefix (`GRADLE_*`). A gate command is decomposer-produced argv running engine-written code, so nothing else in the worker's environment reaches it. `VIBEY_*`, `PG*`, `GIT_*` and `WEBSEARCH_*` (vibey's own web search settings, the SearXNG address's `WEBSEARCH_SEARXNG_URL` among them) can never be declared, nor vibey's Brave Search key under its other name, `BRAVE_SEARCH_API_KEY` (a breaking change for a gate that declared one: give the project's own key or address another name in its own environment, for example `PROJECT_BRAVE_API_KEY`). A project's own test database can be (`TEST_DATABASE_URL`). |

| `test_command` | string | none | How this project runs its tests, for example `uv run pytest`. The planner is told to start every test command with it, a plan that runs the same tool without it is refused at DECOMPOSE, and the BUILD session is told to use it. |
| `working_directory` | string | the repository root | Where BUILD's verify and integrate gates run, relative to the repository, for example `backend`. Commands name their files from there. REVIEW's checks still run at the root. |
| `usage` | string | none | What `test_command` accepts, in a sentence or two; the planner is told it. |
| `accepts` | array of strings | `[]` | When given, the only words that may follow `test_command`, for a wrapper that takes a fixed set of subcommands. A plan with any other is refused at DECOMPOSE. |
| `setup` | string | none | A command run once in each clean checkout, per commit, before that runner's BUILD gates, for example `npm ci`. It runs like a gate: same environment, container and time limit. One that fails fails the gate. |
| `runners` | array of tables | `[]` | `[[gates.runners]]`, one for each further part of the repository: `area` and `test_command` are required; `working_directory`, `usage`, `accepts` and `setup` are optional. A command belongs to the runner whose `test_command` it starts with and runs in that runner's directory; any other command is `[gates]`' own. |
| `services` | array of strings | `[]` | Services already running that the tests need, for example `postgres`. They are named to the planner and the BUILD session, with `env_allow` as where their connection settings are. Naming one neither starts nor checks it; the three commands below do. |
| `services_up` | string | none | Starts a checkout's own services before its BUILD gates, once per commit, for example `./scripts/services.sh up`. It must be safe to run again. |
| `services_health` | string | none | Exits zero when those services answer. It runs before the gates every time; if it fails and `services_up` is declared, the services are started once more. |
| `services_down` | string | none | Removes an integrated work item's services before its checkout is deleted. |
| `review_command` | string | none | The whole suite, run on the finished integration branch before REVIEW, in the directory of the runner whose `test_command` it starts with. A failure is a finding that sends the project back to BUILD, and `DEMO.md` says whether it passed. |

Each gate command, these three included, is given `VIBEY_SERVICE_SCOPE`: a short name unique to
its checkout, safe as a database or container name. Use it so parallel work items do not share
one database and see each other's migrations:

```toml
[gates]
services_up = "sh scripts/services.sh up"        # createdb "app_$VIBEY_SERVICE_SCOPE" || true
services_health = "sh scripts/services.sh check"
services_down = "sh scripts/services.sh down"
test_command = "sh scripts/test.sh"              # exports DATABASE_URL from the same name
```

Commands are run without a shell, so put anything that uses the variable in a script. Services
that do not come up park the job at a `gate_command_unstartable` gate and buy no repair; declare
them for a project that already has what the commands need. Limits: the engine session is not
given the variable; an abandoned or cancelled item's services are not removed; and the
integration branch's are kept for REVIEW.

With any of `working_directory`, `setup` or `runners` declared, the rule that verification passes "with nothing
installed, no network" is replaced by one that states what you declared; declare nothing
and it stays. `vibey new` copies these into the project; to change them later, run
`vibey config refresh` ([CLI reference](cli.md)).

A malformed or forbidden `gates` object is refused by `vibey new` and by the operator
before the project is created, and raises when the worker is built.

```toml
[gates]
timeout_seconds = 1800
env_allow = ["JAVA_HOME", "GRADLE_*", "TEST_DATABASE_URL"]
test_command = "uv run pytest"
working_directory = "backend"
services = ["postgres"]
setup = "uv sync"

[[gates.runners]]
area = "mobile"
test_command = "npx jest"
working_directory = "mobile"
setup = "npm ci"
```

To read a plan before paying to build it, declare `[build] review_plan = true`: BUILD waits at
a `plan_review` gate that lists every item and command, and names any command whose program is
not on the gate's PATH. It does not run the commands, so one that starts and always fails (a
missing theme, say) is not caught there. `vibey plan show` and
`vibey plan set-command` read and correct them; `vibey answer <gate> --choice build` starts.

## `[engine_environment]` { #engine_environment }

An engine session runs model-chosen shell commands, unattended in BUILD and
DEPLOY_EXECUTE. It never inherits the worker's environment. Every engine process (the
run, its `--version`, `doctor` and `--help` probes, and the claudeloop
DESIGN/DECOMPOSE sessions) starts from an allow-list built by
`EngineEnvironmentPolicy` (`infrastructure/engine/services/engine_environment_policy.py`). The
allow-list has three parts:

1. **The system basics, for every engine and every gate command:** `PATH` (with vibey's
   own venv removed), `HOME`, `USER`, `LOGNAME`, `SHELL`, `TMPDIR`, `TMP`, `TEMP`, `LANG`,
   `LANGUAGE`, `LC_*`, `TZ`, `TERM`, `COLORTERM`, `NO_COLOR`, `COLUMNS`, `LINES`,
   `SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`,
   `NODE_EXTRA_CA_CERTS`, `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `ALL_PROXY` (and their
   lower-case forms), `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `XDG_DATA_HOME`,
   `XDG_STATE_HOME`, `XDG_RUNTIME_DIR`, and `__CF_USER_TEXT_ENCODING` (macOS).
2. **What the engine's descriptor declares.** This is its `env_passthrough` and its API
   credential, `auth_env`:

   | Engine | Declared |
   |---|---|
   | `claudeloop` | `ANTHROPIC_API_KEY`, `CLAUDELOOP_*`, `CLAUDE_CODE_*`, `CLAUDE_CONFIG_DIR`, `ANTHROPIC_*` |
   | `claudeloop-local` | `CLAUDELOOP_*`, `CLAUDE_CODE_*`, `CLAUDE_CONFIG_DIR`, `ANTHROPIC_*` |
   | `codexloop` | `OPENAI_API_KEY`, `CODEXLOOP_*`, `CODEX_*`, `OPENAI_*`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT` |
   | `gptossloop` | `GPTOSSLOOP_*` (plus the `GPTOSSLOOP_BASE_URL`/`GPTOSSLOOP_MODEL` vibey derives from `VIBEY_OLLAMA_URL`) |
   | `qwenloop` | `QWENLOOP_*` (plus the `QWENLOOP_BASE_URL` vibey derives from `VIBEY_OLLAMA_URL`; vibey hands qwenloop no model) |

3. **What the project declares.** This is the record's `engine_environment` object,
   declared in `vibey.toml`'s `[engine_environment]` table (copied into the record by
   `vibey new`) or the `VibeyProject` spec's `engineEnvironment` object:

| Field | Type | Default | Notes |
|---|---|---|---|
| `allow` | array of strings | `[]` | Added for every engine. A trailing `*` names a prefix. |
| `engines` | object of engine id → array of strings | `{}` | Added for one engine only, for example `{"claudeloop": ["GH_TOKEN"]}`. Keys must be known engine ids. |

A GitHub token or a cloud credential is on no default list. It reaches only the
engine it is declared for. Some things need declaring:

- claudeloop's GitHub issue import needs `GH_TOKEN` or `GITHUB_TOKEN` for a private
  repository.
- A local MCP server's [`env_allow`](#loops) variable reaches the server only if it reaches the
  `claudeloop`, `claudeloop-local`, `gptossloop` or `qwenloop` session first, so it must also be
  passed through here (or be on the session's list already). `env_allow` only decides which of
  the session's variables the server keeps; a name the session does not have is skipped, and
  claudeloop logs that name, never a value. A remote MCP server is sent no environment at all.

Some names can never be declared, by anyone. For every engine: vibey's own `VIBEY_*`
variables (`VIBEY_PG_URL`, the queue and ledger DSN, among them), libpq's `PG*`, any
name containing `DSN`, `DATABASE_URL`, `PASSWORD` or `PASSWD`, vibey's Brave Search key
under its other names, `BRAVE_SEARCH_API_KEY` and `WEBSEARCH_BRAVE_API_KEY` (a prefix such as
`BRAVE_*` is accepted, but those two names are never passed), and every `WEBSEARCH_*` name,
the form vibey reads each of its own web search settings under (`WEBSEARCH_SEARXNG_URL`, the
local SearXNG's address, among them), together with any prefix that covers one (`WEBSEARCH_*`,
`WEB*`): no session or gate holds a SearXNG address or a Brave key. This is a breaking change
for a project that declared one of these so its own code could use Brave or a SearXNG:
`vibey new` now refuses it and the worker raises, for example,
`... WEBSEARCH_SEARXNG_URL can never be passed to a child process; vibey reads it as its own web
search setting, so give the project's own key or address another name in its own environment
and declare that`. Give the project's own key or address another name in its own environment
(for example `PROJECT_BRAVE_API_KEY` or `PROJECT_SEARXNG_URL`) and declare that. Your own
`vibey.toml` keeps its rules: a local MCP server's `env_allow` may still keep such a name, and
vibey still reads the `WEBSEARCH_*` forms from your own environment. A malformed object,
an unknown key or engine, or a forbidden entry is refused by `vibey new` and the
operator before the project is created, and raises when the worker is built. A
descriptor's own `env_passthrough` is held to the same rule when its adapter is built.

The worker's startup preflight probes each engine with the project's policy, so a
declared credential reaches the auth check the same way it reaches a session.
`vibey doctor` probes with the defaults, because it reads no project record, unless
`--record` names one (`--project`, default the latest): then it probes and runs
conformance with that project's policy, since the health it records is that
project's.

```toml
[engine_environment]
allow = ["JAVA_HOME"]

[engine_environment.engines]
claudeloop = ["GH_TOKEN"]
"claudeloop-local" = ["GH_TOKEN"]
```

## `[human_gates]` { #human_gates }

Which human gates may resolve to their own default answer once they have waited, and how
long each waits first. **Nothing times out unless it is declared here.** A gate's default
is never applied on silence: sub-doctrine 12.d says silence is not consent, and some
defaults act for you -- `deploy_demo_review` defaults to `approve`. Declaring a kind here is
the consent, given in advance, in the repository (the operator's ruling of 2026-09-30).

```toml
[human_gates.timeout_defaults]
choice = 1440          # REVIEW's deployment opt-in resolves to "local_only" after a day
deploy_acceptance = 60 # an unanswered deployment acceptance resolves to "reject"
```

| Field | Type | Default | Notes |
|---|---|---|---|
| `timeout_defaults` | table of gate kind → minutes | `{}` | Each key is a gate kind; each value is a positive whole number of minutes. A gate of a declared kind that carries a default and has waited at least that long is answered with its default by the worker's idle sweep (`application/engine/services/gate_timeout_sweep.py`), through the same path as `vibey answer`: the ledger records it as `GateAnswered` by `gate-timeout`. Every other gate waits for a person, however long, and is still reminded about on the [`[notifications]`](#notifications) schedule. |

Only these kinds can be declared, because only these carry a default this table can turn
into the answer their handler reads: `choice` (default `local_only`), `deploy_interview`
(`accept_defaults`), `deploy_acceptance` (`reject`), `deploy_demo_review` (`approve`) and
`deploy_failure_triage` (`LOOP_DEPLOY_DESIGN`). REVIEW's `approval` gate has no default and
can never time out. Naming any other kind, or a wait that is not a positive whole number,
is refused by `vibey new` before the project exists; a stored declaration that cannot be
honoured makes the sweep answer nothing for that project and log
`gate.timeout_config_invalid`.

## `[sabbath]` { #sabbath }

Sub-doctrine 8.i: from sundown Friday to sundown Saturday nothing writes, merges, tests or
ships code ([ADR-0072](../architecture/decisions/0072-the-sabbath-kept-where-the-machine-stands.md)).
Sundown is computed for the machine the process runs on, with the NOAA algorithm. The same
table is read from `./vibey.toml`, in the folder a `vibey` command runs in (`cli/engine/services/sabbath.py`,
`infrastructure/engine/services/host_sabbath_gate.py`), and from `.vibey-gh.toml` (by the merge train, the promotion and
the heartbeat). An unknown key is refused by name. A command that would rest takes
`--ignore-sabbath` for that one run. **Never commit coordinates**: put them only
in this machine's own `vibey.toml`, in `local_config`, or in `VIBEY_SABBATH_LATITUDE` and
`VIBEY_SABBATH_LONGITUDE`.

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `true` | 8.i has no exception. Turning it off is a declared act, never a missing key. |
| `timezone` | `""` | The IANA zone the civil day is read in. Empty reads the host's own zone (`$TZ`, then `/etc/localtime`). |
| `latitude`, `longitude` | unset | An explicit override. Set both or neither, and only in a file that is never committed. |
| `local_config` | `~/.config/vibey/sabbath.toml` | A per-host TOML file with `latitude` and `longitude`, read when the table has none. |
| `location_service` | `true` | Ask CoreLocation (`CoreLocationCLI`, macOS) or GeoClue (`where-am-i`, Linux) when installed. |
| `offset_minutes` | `0` | Widens every window toward rest, both edges (0–240). It never narrows one. |
| `coarse_margin_minutes` | `90` | Extra widening when the location is only the zone's reference city (0–240). |
| `fallback_opens`, `fallback_closes` | `"14:00"`, `"23:00"` | Friday open and Saturday close, local, when no sundown can be computed (no location, or a polar day). |
| `resume_dispatch` | `true` | At the first heartbeat after the window, re-fire the held merge train and promotion. |
| `lanes_dir` | `~/.local/state/vibey/sabbath-lanes` | Where lanes register "paused for the Sabbath, resume with ...". |

Where the host stands is resolved in this order, and every window names its source:

1. the override;
2. the operating system's location service;
3. the reference city of the host's zone from the system `zone1970.tab`, which is coarse
   and so widened.

There is no IP lookup. The answer is cached for a week and dropped when the zone changes.

`VIBEY_SABBATH_ENABLED=false` (also `0`, `no`, `off`; truthy values re-enable) declares
the Sabbath off for one process without editing a file -- what the Helm cluster-smoke
step uses so `vibey new` does not lawfully decline every Friday evening. It overrides the
table's `enabled` in either direction; unset, the table decides.

```toml
# This machine's own vibey.toml -- never committed. EXAMPLE coordinates only.
[sabbath]
latitude  = 34.97
longitude = -82.44
```

## `[eternity]` { #eternity }

ETERNITY pacing ([#1178](https://github.com/the-vibey-project/vibey/issues/1178)): a worker
runs one job at a time, rests after each so it is busy about `duty_cycle` of the time, and
holds off while the host is strained. It claims nothing while it holds, so jobs wait in the
queue and no lease is held through a rest. Off unless declared. Read from `./vibey.toml` by
`vibey worker` and `vibey eternity`; an unknown key or an out-of-range value is refused.
`VIBEY_ETERNITY=1` (or `0`) overrides `enabled`, and `vibey worker --eternity` turns it on
for that worker.

A strained look waits `backoff_seconds`, doubling up to `max_backoff_seconds`, and lowers
the duty cycle by `duty_step` (never below `duty_floor`); each finished job raises it back.
Leaving strain needs the limit cleared by `recovery_margin`. A signal the host cannot
report is listed as unmeasured and never guessed. The one lane is a file lock, so two
workers on one host do not run two jobs at once. A pending rest is not saved: a restarted
worker starts without it. The Sabbath is checked first and is unaffected.

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `false` | Turn ETERNITY on. |
| `duty_cycle` | `0.8` | Share of time a job may be running. |
| `duty_floor` | `0.3` | The lowest the duty cycle is lowered to. |
| `duty_step` | `0.1` | How far one strained look lowers it, and one finished job raises it. |
| `free_memory_floor` | `0.2` | Least free memory, as a share. |
| `thermal_floor` | `1.0` | Least speed the OS reports (1.0 is unthrottled). |
| `load_ceiling` | `0.8` | Most one-minute load per logical CPU. |
| `swapout_pages_per_minute` | `1000` | Most pages written to swap per minute. |
| `require_ac` | `true` | Hold while the host is on a battery or UPS; an unreadable power source is reported unmeasured. |
| `swap_window_seconds` | `10` | Shortest span a swap rate is taken over; a sooner look reports it unmeasured. |
| `recovery_margin` | `0.05` | Extra clearance needed to leave a back-off. |
| `backoff_seconds` | `60` | First back-off wait. |
| `max_backoff_seconds` | `900` | Longest back-off wait. |
| `lock_file` | `~/.local/state/vibey/eternity-lane` | The file whose lock is the host's one lane. |

```toml
[eternity]
enabled = true
duty_cycle = 0.7
```

## `[host_health]` { #host_health }

What `vibey doctor` says about this host's newest health record ([host health](host-health.md)).
Read from `./vibey.toml` by `vibey doctor` (`cli/engine/services/host_health_doctor.py`); nothing else reads it. Every
key is optional, and an unknown key is ignored.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `record` | string (a path) | the host's own record, `~/.local/state/vibey/host-health/records.jsonl`, else in a vibey checkout the committed `docs/architecture/evidence/host-health.jsonl` | The record to read. `~` is expanded, and a relative path is read from the current folder. |
| `max_age_days` | integer | `14` | How old the newest record may be before `vibey doctor` warns. |
| `required` | boolean | `false` | `true` turns a missing or stale record from a `WARN` into a `FAIL`. |

A `./vibey.toml` that is not valid TOML makes the `host-health` line a `FAIL` that says so.

```toml
[host_health]
max_age_days = 21
required = true
```

## Full example

Two files, because vibey reads them for different things. Both parse, and every key in them
does something today.

**A project's `vibey.toml`**, at the root of its checkout. `vibey new` copies the tables marked
"copied" into the project's record; `build_app` reads the rest when a command runs in this
folder, and needs `[project] name` to do so:

```toml
[project]
name = "my-app"            # required for build_app to read this file

# Copied into the project's record by vibey new:
[engines]
mode = "hybrid"            # the dispatch keys are the only [engines] keys copied
paid_daily_cap = 5

[engines.slots]
gptossloop = 1

[notifications]
enabled = true

[[notifications.webhooks]]
url = "https://ops.example/vibey"
secret = "replace-me"

[telemetry]
enabled = true

[design.interview]
default_scope = "narrowest"

[build.slicing]
max_children = 6

[publish]
mode = "interview"

[gates]
env_allow = ["JAVA_HOME"]

[engine_environment.engines]
claudeloop = ["GH_TOKEN"]

[human_gates.timeout_defaults]
choice = 1440

# Read from this folder by every command that opens the queue:
[queue.reap]
stale_ready_seconds = 900

[design.research]
on_unavailable = "gate"

# Read from the repository root on every reorder request:
[queue.priority]
sources = ["storm"]

# Read by vibey doctor and vibey loops in this folder:
[features]
gptossloop = true          # opt in to the sovereign failover engine; off by default
qwenloop = true            # opt in to the same runner on a Qwen model
```

**Your own `vibey.toml`**, in your configuration folder
(`~/Library/Application Support/vibey/vibey.toml` on macOS, `~/.config/vibey/vibey.toml` on
Linux):

```toml
[hub]
projects_root = "~/vibey-projects"

[web]
fetches_per_hour = 10

[inputs]
max_items = 32

[acp]
default_mode = "observe"
```

These keys are accepted by `parse_config` and currently do nothing, so the examples leave them
out: `[project] repo`, `max_cycles` and `strict_loopback`; `[budget]` `max_*`;
`[engines] enabled`, `weights` and `max_run_minutes`; `[phases.*]`; `[provision]`;
`[isolation] allow_push`; `[deploy] enabled`;
`[telemetry] export_path`; `[qwenloop]`; and `[verify]`.

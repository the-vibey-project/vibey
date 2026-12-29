---
description: "Reference for codexloop, the autonomous OpenAI Codex session runner inside vibey-engine: commands, flags, sandbox, exit codes and how vibey drives it."
---

# codexloop: run OpenAI Codex unattended until the task is done

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** `codexloop` takes a plan file and drives `codex exec` until the
> plan is done, without waiting on a person.
>
> It ships inside `vibey-engine`. You need the Codex CLI (`codex` 0.40 or newer on `PATH`), signed in
> with `codex login` or an `OPENAI_API_KEY`. Two commands take you to a first run:
>
> ```bash
> codexloop doctor
> codexloop run plan.md
> ```
>
> It never treats `insufficient_quota` as a rate limit that will reset.

In vibey, `codexloop` is one of the two paid engines. Unlike claudeloop, it takes no capability
snapshot.

`codexloop` lives in [the vibey monorepo](https://github.com/the-vibey-project/vibey), at
[`src/vibey/domain/codexloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/codexloop)
(vibey ADR-0021). It is no longer published on its own. It ships inside the
[`vibey-engine`](https://pypi.org/project/vibey-engine/) package, so `pip install vibey-engine`
installs it (vibey ADR-0037).

[![Ships in vibey](https://img.shields.io/pypi/v/vibey-engine?label=ships%20in%20vibey)](https://pypi.org/project/vibey-engine/)
[![Python versions](https://img.shields.io/pypi/pyversions/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![CI](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)

## What problem this solves

Codex sessions hit usage limits, and from the outside you cannot tell what happened:

- **Did the task finish?** When a `codex exec` process exits, you only know that the *turn* ended. The
  *task* may not be done.
- **Will waiting help?** An HTTP 429 from OpenAI is two different failures behind one status code. One
  is a window that resets on its own (`rate_limit_exceeded`, `usage_limit_reached`). The other is a
  billing wall that never resets, however long you wait (`insufficient_quota`,
  `credit_balance_exhausted`). OpenAI's own guidance is not to retry the second kind.

`codexloop` tells these cases apart automatically, so you can hand it a plan and walk away. It resumes
safely across usage windows. If you top up or a plan window resets while it is waiting, it notices on
the next probe. It does not wait for a fixed deadline.

It is an onion-architected session runner, which means that its core logic does not depend on the
outside world. It is also a generated command line for the OpenAI SDK (`codexloop api`).

The design is a deliberate transplant of
[claudeloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/claudeloop): the
same state machine, ports and run-directory layout, aimed at the OpenAI stack. There is **no Anthropic
dependency**.

Its primary transport is `codex exec --json`, run as a subprocess. The official TypeScript Codex SDK
does exactly the same under the hood
([ADR 0002](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/codexloop/0002-subprocess-codex-exec.md)).

## Install

You need **Python 3.12+**, **macOS or Linux**, and the
[Codex CLI](https://github.com/openai/codex) (`codex` ≥ 0.40 on `PATH`). Windows is not a supported
target.

```bash
pipx install vibey-engine
codexloop --version
```

You should see `codexloop 1.0.1` (or the version you installed). `uv tool install vibey-engine` and
`pip install vibey-engine` work too. Each installs the whole family, and codexloop is one of its
console scripts.

`vibey-engine` does not install the Codex CLI. Install it yourself, from the link above.

### Sign in

Sign in with `codex login`, **or** set `OPENAI_API_KEY`. Then check which one is active:

```bash
codexloop doctor
```

It reports the active auth mode and never guesses.

The [getting-started guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/getting-started.md)
has a from-source setup.

## Quickstart

Check your setup, then start a run from a plan file:

```bash
codexloop doctor    # version, login, probes, MCP OAuth
codexloop capacity  # ChatGPT plan windows, when known
codexloop run plan.md --max-turns 20
```

To continue later:

```bash
codexloop resume --last
codexloop threads            # this product's run registry
codexloop resume <thread-id>
```

Replace `<thread-id>` with an id from `codexloop threads`.

While a run is active, control it from a second terminal in the same directory:

```bash
codexloop status
codexloop logs
codexloop prompt --now "Also cover the error path"
codexloop model <model>
codexloop effort high        # low | medium | high
codexloop approval never     # approval policy
codexloop sandbox workspace-write  # sandbox mode
codexloop watch --follow     # --replay: Textual stream UI
```

Replace `<model>` with a Codex model name. A change is queued for the next control boundary. `prompt`
also takes `--next-turn` in place of `--now`.

End a run, and undo its work if you need to:

```bash
codexloop stop       # stop at the next control boundary
codexloop wind-down --reason "capacity exhausted"
codexloop savepoints
codexloop unwind 1   # git restore (refuses while live)
```

`wind-down` finishes the turn, writes a handoff and exits 75.

`codexloop api models list` calls an OpenAI SDK endpoint. Every endpoint has a generated command like
it.

## Allow network access

Network access is off by default in the `workspace-write` sandbox. A task that needs PostgreSQL or HTTP
access must be given it. Turn it on in one of three ways:

- for one run: `codexloop run plan.md --network-access`;
- for one process: `CODEXLOOP_NETWORK_ACCESS=true`;
- in `codexloop.toml`: `network_access = true`.

This permits outbound command networking generally. It is not an allowlist for localhost or PostgreSQL
only, so use it only for trusted tasks.

Runs record the effective `sandbox_mode` and `network_access` values in
`.codexloop/runs/<run_id>/meta.json`.

## Choose a transport

A *transport* is how codexloop talks to Codex. The default is `exec`.

`--transport app-server` opts into the experimental Codex app-server protocol. It falls back to `exec`
when app-server is unavailable
([ADR 0009](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/codexloop/0009-optional-app-server.md)).

The app-server transport cannot currently express network access. So codexloop uses the exec transport
whenever network access is enabled.

## Commands

Every command below is in `codexloop --help` and
`src/vibey/cli/codexloop/controllers/app_support.py`.

### Start, steer and stop a run

| Command | What it does |
|---|---|
| `run PLAN` | Start a run from a markdown plan and drive it to an end. |
| `resume [THREAD_ID] [--last] [--transport]` | Continue a run. |
| `stop [--run-id]` | Request a graceful stop at the next control boundary. |
| `wind-down [--run-id] [--reason TEXT]` | Request a graceful wind-down at the next control boundary. |
| `prompt TEXT (--now \| --next-turn) [--run-id]` | Queue an operator prompt. |
| `model`, `effort`, `approval`, `sandbox`, `cwd` | Queue a change for the next control boundary. |

- **`resume`** takes an explicit thread id (the default), or the most recent catalog entry with
  `--last`.
- **`prompt`** needs exactly one of `--now` and `--next-turn`.

### See what a run is doing

| Command | What it does |
|---|---|
| `status [RUN_ID]` | Show the persisted state of a run (default: the latest). |
| `logs [RUN_ID]` | Print the run's `events.jsonl` (default: the latest). |
| `watch [RUN_ID] [--follow] [--interval S] [--replay]` | Show a snapshot of persisted run state. |
| `runs` | List run directories under `.codexloop/runs/`. |
| `threads` | List this product's run registry (not vendor Codex sessions). |
| `capacity` | Show ChatGPT plan windows when known, and say so plainly when not. |
| `doctor [--cwd PATH]` | Check auth mode, probe strategies and other pre-flight gates. |

- **`watch --follow`** repeats the snapshot every `--interval` seconds (default 1.0).
- **`watch --replay`** opens the Textual stream UI.

### Save, restore and clean up

| Command | What it does |
|---|---|
| `snapshot [NAME] [--restore NAME]` | Create or restore a filesystem snapshot for the active run. |
| `savepoints` | List numbered git save points. |
| `unwind TO [--backup \| --no-backup]` | Hard-reset to a save point. |
| `reset [--label LABEL]` | Record a save point. |

- **`unwind`** takes a number, sha prefix or label. It refuses while a run is live, and keeps a backup
  ref by default.
- **`reset`** makes a commit if the tree is dirty, else a ref tag only. The default label is `reset`.

### The API

`api …` is the generated 1:1 OpenAI SDK REST surface.

### `run` flags

| Flag | Default | Meaning |
|---|---|---|
| `--run-id` | generated | Name the run. |
| `--transport exec\|app-server` | `exec` | See [Choose a transport](#choose-a-transport). |
| `--model` | none | The Codex model. |
| `--max-turns`, `--max-wait` | none | Caps on turns and on capacity waiting. |
| `--network-access` / `--no-network-access` | off | See [Allow network access](#allow-network-access). |
| `--stream-ui` | off | The full-screen stream view. |

### Global flags

- `--version` prints the version.
- `-v`/`--verbose` adds detail and can be repeated: `-v` debug, `-vv` also third-party libraries,
  `-vvv` full payloads.
- `-q`/`--quiet` shows warnings and errors only.
- `--log-level` sets the log detail and overrides `-v`.
- `--log-file` also writes redacted JSON lines to a file.

These are codexloop's own. vibey's `-v` prints vibey's version.

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | Success. |
| `1` | Failure. |
| `2` | Usage error. |
| `75` | Wound down on purpose (`wind-down`). A handoff was written. |
| `130` | Stopped by the operator. |

### Files and fixed values

| Item | Value |
|---|---|
| Env prefix | `CODEXLOOP_*` |
| State dir | `.codexloop/runs/<run_id>/` |
| Auth | `OPENAI_API_KEY` **or** `codex login` (`$CODEX_HOME/auth.json`), never mixed |
| Done marker | `CODEXLOOP_TASK_FULLY_COMPLETE` |
| Effort levels | `low` / `medium` / `high` (Codex `model_reasoning_effort`) |
| Minimum Codex CLI | 0.40 |

## How vibey drives codexloop

- **A paid engine.** codexloop is one of vibey's two paid engines (tier PAID). vibey prefers local
  engines. It falls back to paid ones only when no local engine is eligible (vibey ADR-0038).
- **No capability snapshot.** codexloop has no `--capabilities` flag, and vibey's codexloop descriptor
  declares none (`src/vibey/infrastructure/engine/services/claudeloop_local_descriptors.py`).
- **What that costs you.** A BUILD run on codexloop does not get the locked plugins, skills and MCP
  servers. vibey's loop capability bundle (ADR-0103) gives those to claudeloop and the local runner.
- **Environment.** vibey passes `OPENAI_API_KEY`, `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_ENDPOINT`
  through to the run. It also passes the `CODEXLOOP_*`, `CODEX_*` and `OPENAI_*` variables.

## Why it's different from just retrying on 429

HTTP 429 is the status code for "too many requests". A simple script waits and tries again.

| | Naive retry | `codexloop` |
|---|---|---|
| Sees an HTTP 429 | Sleeps a fixed duration, retries | Reads the **body first**, before the status |
| Credits exhausted | Sleeps forever, because no reset time exists | Probes on a bounded backoff and tells you it needs you |
| Plan window (5-hour / weekly) | Guesses a sleep | Reads the reset time when the vendor supplies it |
| Turn ends vs. task ends | A marker string, with no structured signal | A structured verdict via `codex exec --output-schema` |
| Approval prompts | Hangs, or you reach for `--full-auto` | Never asks, and stays confined to the sandbox |
| Bare `codex` TUI | Waits on a TTY | Never invoked |

**Reading a 429.** codexloop looks at `error.code` and `error.type`:

- `rate_limit_exceeded` and `slow_down` are short throttles.
- `usage_limit_reached` is a plan window.
- `insufficient_quota`, `credit_balance_exhausted` and `usage_not_included` are billing walls.

**Waiting.**

- `CreditsExhausted` structurally has no `resets_at` field, so nothing can wait for a reset that does
  not exist.
- For a plan window, codexloop reads `Retry-After` or the plan-window resets. Without them, it falls
  back to a bounded probe under `--max-wait`, never a blind sleep.

**Knowing the task is done.** A marker string is easily confused with a truncated limit message. So the
done marker (`CODEXLOOP_TASK_FULLY_COMPLETE`) is only the fallback, and *no signal is never
completion*.

**Never blocking on a person.**

- It passes `-c approval_policy=never` **plus** `-c sandbox_mode=workspace-write`, so a run is
  non-blocking *and* confined.
- `danger-full-access` is available only behind a loud opt-in.
- Codex's `--full-auto` was deprecated, then removed.
- The code that builds the command forbids the bare TUI, and starts the child with stdin closed.

For the full reasoning, see the
[architecture overview](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/architecture/index.md)
and
[ADR 0003 on exhausted credits](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/codexloop/0003-credits-exhausted.md).

## Project status

`codexloop` ships inside `vibey-engine` 1.0.1. This is what runs today:

- the onion core and the `codex exec` gateway;
- the layered capacity probe (exec floor, optional app-server, rollout tail);
- the control plane, `--run-id` and wind-down;
- the generated OpenAI REST CLI, with a drift gate that fails when it no longer matches the SDK;
- the optional app-server transport with exec fallback;
- the `-v`/`-q` verbosity ladder;
- capacity forecasting (measurement only, off by default).

The milestone labels in the plan records are history.

CI holds its code, with the rest of `vibey-engine`, to 100% line and branch coverage in each of the
enforced layers (`.github/workflows/ci.yml`). It runs on Python 3.12, 3.13 and 3.14. `pytest -m system`
runs a scripted agent with no OpenAI account. `pytest -m live` is opt-in.

No Homebrew formula is published for codexloop. Install it with `vibey-engine`.

## Documentation

The full docs are MkDocs Material sources in the
[`docs/`](https://github.com/the-vibey-project/vibey/tree/develop/docs/codexloop) directory of the vibey
monorepo. They start at
[`docs/index.md`](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/index.md). The
standalone `codexloop` Pages site has been retired.

| Page | What it covers |
|---|---|
| [Getting started](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/getting-started.md) | Install, preflight, first run, transports |
| [Generated REST surface](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/guides/rest-api-surface.md) | `codexloop api …`, 1:1 over the `openai` SDK resource tree |
| [Architecture](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/architecture/index.md) | The onion layers |
| [Decision records](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/codexloop/index.md) | The twelve decisions, and why each was made |
| [CLI reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/reference/cli.md) | Command index |
| [Contributing](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/contributing.md) | Setup, tests, coverage floors |
| [Publishing](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/publishing.md) | Publishing |
| [Plans](https://github.com/the-vibey-project/vibey/tree/develop/docs/codexloop/plans) | Design record, vendor research notes, shared transplant outline |
| [Changelog](https://github.com/the-vibey-project/vibey/blob/develop/docs/history/codexloop-changelog.md) | Release notes |

- The REST surface page also covers `--provider openai|azure|custom` and the drift gate.
- The plans are a GitHub tree, not in the site nav.
- Changelog entries up to 2026-08 were written by release-please, which vibey ADR-0028 retired.

## Getting help

| I want to... | Go to |
|---|---|
| Read the docs | [`docs/`](https://github.com/the-vibey-project/vibey/tree/develop/docs/codexloop) |
| Ask a question | [Discussions](https://github.com/the-vibey-project/vibey/discussions) |
| Report a bug or request a feature | [Issues](https://github.com/the-vibey-project/vibey/issues) (use the templates) |
| Report a vulnerability | [SECURITY.md](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md) (private) |

[SUPPORT.md](https://github.com/the-vibey-project/vibey/blob/develop/SUPPORT.md) has the same map.

## Security

By design, this tool runs Codex with `approval_policy=never`, because nobody is there to answer a
prompt. It confines Codex to `sandbox_mode=workspace-write` by default. It also handles OpenAI
credentials. Read
[SECURITY.md](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md) for the threat model
and how to report a vulnerability.

## Contributing

[CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md) has the
gitflow branch model, the Conventional Commits requirement, and how to run every quality gate locally.

- The GitHub default branch is **`develop`**. Feature PRs go into `develop`, not `main`.
- By contributing you agree that your work is licensed under the same MIT License as the rest of the
  repository.
- You also agree to follow the
  [Code of Conduct](https://github.com/the-vibey-project/vibey/blob/develop/CODE_OF_CONDUCT.md).

Coding agents get the same guidance in each tool's own files:

- Claude Code: [CLAUDE.md](https://github.com/the-vibey-project/vibey/blob/develop/CLAUDE.md) +
  [`.claude/skills/`](https://github.com/the-vibey-project/vibey/tree/develop/.claude/skills/)
- Cursor: [`.cursor/rules/`](https://github.com/the-vibey-project/vibey/tree/develop/.cursor/rules/)
- Codex: [AGENTS.md](https://github.com/the-vibey-project/vibey/blob/develop/AGENTS.md) +
  [`.agents/skills/`](https://github.com/the-vibey-project/vibey/tree/develop/.agents/skills/)
- Antigravity: [GEMINI.md](https://github.com/the-vibey-project/vibey/blob/develop/GEMINI.md) +
  [`.agent/rules/`](https://github.com/the-vibey-project/vibey/tree/develop/.agent/rules/)

## Related projects

There are two paid `*loop` runners with the same contract and different vendors. They share one domain
state machine, one set of application ports, and one `.<name>loop/runs/<id>/` layout. Pick the one
that matches the agent you pay for:

| Runner | Drives | Command |
|---|---|---|
| [claudeloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/claudeloop) | Claude Code (Anthropic) | `claudeloop` |
| **codexloop** (this package) | OpenAI Codex / GPT | `codexloop` |

Both ship inside the [`vibey-engine`](https://pypi.org/project/vibey-engine/) package, so one
`pip install vibey-engine` puts both commands on `PATH` (vibey ADR-0037).

### vibey

[vibey](https://github.com/the-vibey-project/vibey) is a free and open-source AI principal software
engineer: a copilot for your Claude Code or Codex session. It runs work through a PostgreSQL-backed
queue. The stages are INTAKE, DESIGN, an optional VISUAL_DESIGN stage, BUILD and REVIEW, then three
opt-in deployment stages.

It drives five engines:

- `claudeloop` and `codexloop`, which are paid.
- `gptossloop`, the opt-in sovereign failover on GPT-OSS, and `qwenloop`, opt-in on Qwen. Both are
  local, from the runner in
  [`src/vibey/domain/qwenloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/qwenloop).
- `claudeloop-local`, claudeloop on a local profile. It is paid-side and runs only when declared
  (vibey ADR-0137).

A local engine takes work only when named (vibey ADR-0143). `cursorloop` and `agyloop` were retired by
vibey ADR-0078.

Background reading:

- the [vibey research paper](https://the-vibey-project.github.io/vibey/main/paper/)
  ([PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf));
- the vibey book ([PDF](https://the-vibey-project.github.io/vibey/main/book.pdf),
  [EPUB](https://the-vibey-project.github.io/vibey/main/book.epub),
  [print HTML](https://the-vibey-project.github.io/vibey/main/book-print.html)).

### Other packages

- [vibey-bootstrap](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/bootstrap)
  is an Azure Functions cross-cutting layer: App Config + Key Vault + App Insights bootstrap, Service
  Bus plumbing and a scaffold CLI.
- [vibey-skills](https://github.com/the-vibey-project/vibey/tree/develop/plugins) is a versioned Agent
  Skills marketplace and a deterministic context-packet engine.

## License

MIT. See [LICENSE](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE).

## Where next

- [Getting started](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/getting-started.md):
  preflight and a first run, step by step.
- [The claudeloop README](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/README.md):
  the same contract for Claude Code, with capability snapshots and a free local profile.
- [ADR 0003 on exhausted credits](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/codexloop/0003-credits-exhausted.md):
  why a billing wall is never waited on.

## Say it in one line

codexloop drives `codex exec` from a plan to Done without a person at the keyboard. It reads a 429's
body to tell a rate limit that resets from a billing wall that never will.

---

Built by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com) · [more open source](https://vibewithadam.matthewsteinberger.com/open-source)

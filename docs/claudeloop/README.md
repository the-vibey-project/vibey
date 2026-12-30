---
description: "Reference for claudeloop, the autonomous Claude Code session runner inside vibey-engine: commands, flags, exit codes, files and how vibey drives it."
---

# claudeloop: run Claude Code unattended until the task is done

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** `claudeloop` takes a plan file and drives a Claude Code session
> until the plan is done, without waiting on a person.
>
> It ships inside `vibey-engine`. You need an authenticated Claude account. The Claude CLI comes
> bundled with `claude-agent-sdk`. Two commands take you to a first run:
>
> ```bash
> claudeloop doctor
> claudeloop run plan.md
> ```
>
> It also tells two kinds of limit apart: a rate-limit window, which resets, and exhausted credits,
> which never do.

In vibey, `claudeloop` is the default paid engine. With a local backend profile, the same binary runs
as the `claudeloop-local` engine at no cost.

`claudeloop` lives in [the vibey monorepo](https://github.com/the-vibey-project/vibey), at
[`src/vibey/domain/claudeloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/claudeloop)
(vibey ADR-0021). It is no longer published on its own. It ships inside the
[`vibey-engine`](https://pypi.org/project/vibey-engine/) package, so `pip install vibey-engine`
installs it (vibey ADR-0037).

[![Ships in vibey](https://img.shields.io/pypi/v/vibey-engine?label=ships%20in%20vibey)](https://pypi.org/project/vibey-engine/)
[![Python versions](https://img.shields.io/pypi/pyversions/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![CI](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)

## What problem this solves

Claude Code sessions hit usage limits, and from the outside you cannot tell what happened:

- **Did the task finish?** When a `claude -p` call ends, you only know that the *turn* ended. The
  *task* may not be done.
- **Will waiting help?** A five-hour window resets on its own. An exhausted credits balance never
  does, no matter how long you wait. Both look like a rejection.

`claudeloop` tells these cases apart automatically, so you can hand it a plan and walk away. If you
top up your credits while it is waiting, it notices on the next probe. It does not wait for a fixed
deadline.

It is an onion-architected session runner, which means that its core logic does not depend on the
outside world. It is also a full command line for the Anthropic SDK (`claudeloop api`).

The project began as
[`legacy/claude_autoresume.py`](https://github.com/the-vibey-project/vibey/blob/develop/scripts/claudeloop/legacy/claude_autoresume.py).
That single-file script called `claude -p` and scraped its output with regular expressions.
`claudeloop` replaces it with a tested, typed package built on the official `claude-agent-sdk`. The
[architecture decision records](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/claudeloop/0001-onion-architecture-with-import-linter.md)
explain each change.

## Install

You need **Python 3.12+** and **macOS or Linux**. Windows is not a supported target.

```bash
pipx install vibey-engine
claudeloop --version
```

You should see `claudeloop 1.0.1` (or the version you installed). `uv tool install vibey-engine` and
`pip install vibey-engine` work too. Each installs the whole family, and claudeloop is one of its
console scripts.

### Sign in

Sign in to Claude Code. A run uses that subscription by default.

To bill an API key instead, set `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` and pass
`--allow-api-key` to `claudeloop run`. Without the flag, a run ignores both variables, so a key left
in your shell cannot run up a bill. `resume` has no such flag, so it always uses the subscription.

You do not need a separate Claude Code install. `claudeloop doctor` looks first for the Claude CLI
bundled with `claude-agent-sdk`, then for `claude` on `PATH`. The SDK launches them in the same
order. A local backend profile needs no Anthropic account at all (see
[Run it for free on a local model](#run-it-for-free-on-a-local-model)).

The [installation guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/getting-started/installation.md)
has the requirements and a from-source setup.

## Quickstart

Check your setup, then start a run from a plan file:

```bash
claudeloop doctor
claudeloop run handoff.md
```

`claudeloop run` prints the run id on stderr when it starts. To continue later:

```bash
claudeloop resume
claudeloop resume --session-id <id>
```

The first form picks up whatever you were last working on. For the second, replace `<id>` with a session id from `claudeloop sessions`.

While a run is active, control it from a second terminal in the same directory:

```bash
claudeloop status
claudeloop logs -f --chatter
claudeloop prompt --now "Also cover the error path"
claudeloop preset high           # or: model / effort
claudeloop permission-mode plan
claudeloop attach ./notes.md
claudeloop response retry
claudeloop watch --stream
claudeloop snapshot
```

- `effort` takes `low|medium|high|xhigh|max`.
- `permission-mode` changes a running session. At the start, it is always bypass.
- `watch --stream` is a live view. Use `--replay` for history.
- `snapshot` writes handoff JSON to `.claudeloop/runs/<id>/snapshots/`.

End a run, and undo its work if you need to:

```bash
claudeloop wind-down
claudeloop stop
claudeloop savepoints
claudeloop unwind --to 1
```

- `wind-down` finishes the turn, writes `handoff.json` and exits 75.
- `stop` is a soft stop. It writes `stop-summary.md` and exits 130.
- `unwind`, after a stop, restores a git save point.

`claudeloop api models list` calls an Anthropic SDK endpoint. Every endpoint has a generated command
like it.

The [run resources and chat ops guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/run-resources-and-chat-ops.md)
covers attachments, skills/MCP, memories, chat metadata and slash commands.

## Run it for free on a local model

A *backend profile* points claudeloop at another server. Add a `[profiles.NAME]` table with a
`base_url` to `claudeloop.toml` or `~/.config/claudeloop/config.toml`. claudeloop then runs against
that local Anthropic-compatible server, such as Ollama. The paid `ANTHROPIC_API_KEY` is blanked, and
cost is recorded as $0.

Check the profile first:

```bash
claudeloop doctor --profile local
claudeloop run handoff.md --profile local
```

The [local backend guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/local-backend.md)
lists the profile's keys.

## Commands

Every command below is in `claudeloop --help` (the man page) and
`src/vibey/cli/claudeloop/controllers/app.py`.

### Start, steer and stop a run

| Command | What it does |
|---|---|
| `run PLAN_FILE` | Start a session from a markdown plan and drive it to an end. |
| `resume [--session-id ID]` | Continue a session. |
| `stop [--run-id ID]` | Finish the turn or abort a wait, then exit 130. |
| `wind-down [--run-id ID] [--reason TEXT]` | Finish the turn, hand off, then exit 75. |
| `prompt (--now \| --at-break) TEXT` | Inject operator text. |
| `model NAME` / `effort LEVEL` / `preset NAME` | Change the run at a turn boundary. |
| `permission-mode MODE` | Change what the agent may do without asking. |
| `cwd DIR` | Change the working directory (reconnects the session). |
| `slash /COMMAND` | Inject an allow-listed slash command, never raw shell. |
| `tool approve\|deny REQUEST_ID` | Resolve a pending Manual-mode tool approval. |
| `response copy\|good\|bad\|retry` | Copy the last turn, rate it, or re-queue the prompt. |

- **`run`** ends at Done, Blocked, budget exhaustion, max-wait, auth failure or operator stop.
- **`resume`** without `--session-id` picks the most recently modified session for the current
  directory, and says which.
- **`stop`** writes `stop-summary.md`.
- **`wind-down`** writes `handoff.json`, which names every artifact. `--reason` defaults to
  `operator`.
- **`prompt`** needs exactly one flag. `--now` uses the text for the next turn. `--at-break` queues it
  until a natural break.
- **`permission-mode`** takes `bypass`, `manual`, `accept-edits`, `plan` or `auto`. Sessions
  always start in bypass, so a run can return to it later.

### See what a run is doing

| Command | What it does |
|---|---|
| `status [--run-id ID]` | Show the latest `status.json`. |
| `logs [--run-id ID] [-f] [--chatter]` | Print or follow the run's redacted `events.jsonl`. |
| `watch [--follow \| --no-follow] [--stream] [--replay] [--speed N]` | Follow `bus.jsonl` state changes, or a full-screen token stream. |
| `runs` | List run directories under `.claudeloop/runs/`. |
| `sessions [--cwd PATH]` | List known Claude Code sessions (read-only). |
| `doctor [--profile NAME]` | Run the checks before a long run. |

- **`status`** holds the phase, attempt, session id, model/effort, capacity subtype and
  `waiting_until`.
- **`logs --chatter`** keeps only `chatter.*` events.
- **`doctor`** checks that the Claude CLI is present, plus authentication, MCP servers, SDK import, API
  surface and cwd safety. With a local profile, it checks the profile's token, its `base_url`, every
  model it names, and real tool calls on each tier.

### Save, restore and clean up

| Command | What it does |
|---|---|
| `snapshot [--out PATH] [--bundle \| --no-bundle]` | Write a handoff snapshot under `snapshots/`. |
| `savepoints` | List git save points (`refs/claudeloop/<run_id>/<n>`). |
| `unwind --to N [--backup \| --no-backup]` | Reset the worktree to a save point. |
| `reset --yes` | Delete the project's `.claudeloop/` control plane. |

- **`snapshot`** can include a bundle. It copies attachments, memories, artifacts and a Claude Code
  transcript when one is found. A missing transcript is recorded, never invented.
- **`unwind`** refuses while the run is live, and makes a backup ref by default.
- **`reset`** refuses while a run is live. It never touches the worktree or `~/.claude/`.

### Resources, chat and the API

| Command | What it does |
|---|---|
| `attach`, `unattach`, `folder`, `skill`, `plugin`, `connector`, `github`, `research`, `web-search` | Manage run-scoped resources. |
| `memory`, `artifact` | Native memories (`*.md`) and artifacts under the run directory. |
| `chat` | Local session metadata (pin, rename, share, project). |
| `voice`, `speak` | Optional text-to-speech and speech-to-text. |
| `api …` | The generated 1:1 Anthropic SDK REST surface. |

- **`chat share`** writes a local export bundle, not a Claude.ai share.
- **`voice` and `speak`** use `vibey-engine[voice]`, or the system `say`/`espeak`.
- **`api`** has a CI drift gate, which fails when the commands no longer match the SDK.

### `run` and `resume` flags

Both commands take these flags:

| Flag | Default | Meaning |
|---|---|---|
| `--cwd DIR` | current directory | Working directory for the run. |
| `--max-turns`, `--max-dollars`, `--max-wait SECONDS` | none | Caps on turns, reported USD cost, and capacity waiting. |
| `--profile NAME` | Anthropic | A backend profile (`[profiles.NAME]`). |
| `--model NAME` | alias `low` (`claude-sonnet-5-6`) | An alias (`low`, `medium`, `high`) or a raw model id. |
| `--effort LEVEL` | `medium` | `low`, `medium`, `high`, `xhigh`, `max`. |
| `--preset NAME` | none | `low`, `medium` or `high` sets model and effort. |
| `--auto-model` / `--no-auto-model` | on | Automatic escalation and cost-aware downgrade. |
| `--continue-prompt TEXT` | built in | The prompt for later turns. |
| `--done-marker TEXT` | built in | The fallback completion marker. |
| `--log-level` | `INFO` | Log detail. |
| `--log-file` | none | Also write a JSON log file. |
| `--log-chatter full\|summary\|off` | none | How much prompt and response text is logged. |
| `--stream-ui` | off | The full-screen stream view. |
| `--wind-down-at WHEN` | none | Wind down at an ISO 8601 time, or after `+2h`, `+90m`. |

`resume` refuses a session that last ran on another backend. The `high` preset is `claude-fable-5-2` at
`max`.

Only `run` takes these:

| Flag | Default | Meaning |
|---|---|---|
| `--run-id` | generated | Name the run, so a supervisor can attach while it runs. |
| `--attach PATH`, `--add-folder PATH`, `--skill NAME`, `--plugin NAME` | none | Declare run resources up front (repeatable). |
| `--from-github OWNER/REPO`, `--import-issue OWNER/REPO#N` | none | A GitHub repo or issue as run resources. |
| `--connector NAME=JSON\|url` | none | An MCP connector (repeatable). |
| `--append-system-prompt TEXT` | none | Append to the system prompt (repeatable). |
| `--web-search`, `--deep-research` | off | Enable the web-search tool flag, or local research-job recording. |
| `--permission-mode MODE` | `bypass` | `bypass`, `manual`, `accept-edits`, `plan`, `auto`. |
| `--slash /COMMAND` | none | An initial validated slash command. |
| `--allow-api-key` | off | Let the run use an API key from the environment. |
| `--max-buffer-size BYTES` | 52428800 (50 MiB) | The SDK's JSON message buffer. |
| `--capabilities PATH` | none | The run's locked capability document. |
| `--strict-mcp` | off | Use only the MCP servers this run is given, none from your settings, plugins or claude.ai connectors. Kept on `resume`. vibey always passes it. |
| `--confine-writes` | off | Refuse file-tool edits outside the run's folder, `--add-folder` folders and the temporary folder. Shell commands are not judged; only a container holds those in. Kept on `resume`. vibey passes it to BUILD sessions. |
| `--no-save-points` | off | Commit nothing in the repository the run works in. vibey passes it to DESIGN and DECOMPOSE sessions, which run in your own checkout. |

vibey writes the `--capabilities` document (ADR-0103). It names the run's plugins, skills and folders.
No user, project or local settings are loaded beside it. A refused document exits 78 before the
session starts.

### Global flags

- `--version` prints the version.
- `--help`, `-h` and `--man` print the manual page.
- `-v` adds detail and can be repeated: `-v` debug, `-vv` also third-party libraries, `-vvv` full
  payloads.
- `-q`/`--quiet` shows warnings and errors only.
- `--log-level` and `--log-file` work as above.

These are claudeloop's own. vibey's `-v` prints vibey's version.

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | Success: a Done verdict, every doctor check passed, or an inspection command succeeded. |
| `1` | Blocked, budget or max-wait exhausted, auth failed, a doctor check failed, or another error. |
| `2` | Usage error. |
| `75` | Wound down on purpose (`wind-down`). |
| `78` | Backend misconfigured, or a refused `--capabilities` document. |
| `130` | Soft-stopped by `claudeloop stop` or an equivalent interrupt. |

- **Exit 2** covers `prompt` without exactly one of `--now`/`--at-break`, an unknown `--profile`, and
  resuming on another backend.
- **Exit 75** leaves `runs/<id>/handoff.json`, which names every artifact, so a supervisor can resume
  elsewhere.
- **Exit 78** means the backend is unreachable, the model is missing, or the model failed to load.
  Waiting will not fix it.

### Files

| Path | What it holds |
|---|---|
| `claudeloop.toml` | Optional per-project configuration in the working directory. |
| `~/.config/claudeloop/config.toml` | Optional user configuration. |
| `.claudeloop/runs/<run_id>/` | The control plane of one run. |
| `.claudeloop/chats/<session_id>.json` | Native chat metadata. |

Later settings beat earlier ones: the user file, then the cwd file, then environment, then flags.
Environment overrides use the `CLAUDELOOP_` prefix, for example `CLAUDELOOP_MAX_TURNS`,
`CLAUDELOOP_PROFILE` and `CLAUDELOOP_MAX_BUFFER_SIZE`. The man page lists them all.

A run's directory holds:

- **State:** `meta.json`, `status.json`, `bus.jsonl` and `run.lock`.
- **Records:** `events.jsonl`, `audit.jsonl`, `savepoints.jsonl` and `stop-summary.md`.
- **Folders:** `inbox/`, `resources/`, `memories/`, `artifacts/` and `snapshots/`.

## How vibey drives claudeloop

- **Two engines, one binary.** The `claudeloop` engine is vibey's default paid engine (tier PAID).
  The `claudeloop-local` engine is the same binary run with `--profile local`. It is also tier PAID.
- **`claudeloop-local` is declared-only.** It is not declared by default, so name it in
  `[engines].enabled` (ADR-0137). To use another profile, set `[engines.claudeloop_local] profile` or
  `VIBEY_CLAUDELOOP_LOCAL_PROFILE` (ADR-0064;
  `src/vibey/infrastructure/engine/services/claudeloop_local_descriptors.py`).
- **Effort.** vibey maps its effort ladder onto `--preset` and `--effort`. At `max` and `ultra` it
  passes `--preset high --effort max`. At ULTRA it passes no `--max-turns` (ADR-0063).
- **Capability snapshot.** BUILD writes the run's locked capability document. It starts every
  claudeloop run with `--capabilities PATH` (ADR-0103).
- **Web tools.** The snapshot's `[loops] builtin_web` decides the built-in web tools. So vibey passes
  no `--web-search` or `--deep-research`, and claudeloop refuses `--web-search` beside a snapshot that
  switches those tools off.

## Why it's different from just retrying on 429

HTTP 429 is the status code for "too many requests". A simple script waits and tries again.

| | Naive retry | `claudeloop` |
|---|---|---|
| Sees an HTTP 429 | Sleeps a fixed duration, retries | Classifies *why* it was refused |
| Credits exhausted | Sleeps forever, because no reset time exists | Probes on a bounded backoff and tells you it needs you |
| A credit top-up arrives mid-wait | Not noticed until the fixed sleep ends | Noticed on the next scheduled probe |
| Turn ends vs. task ends | A marker string, with no structured signal | A structured JSON verdict each turn |
| Asked a clarifying question | Hangs waiting for stdin, or fabricates an answer | Denies the tool call with guidance |

- **The two reasons** for a refusal are a rate-limit window, which can be waited out, and exhausted
  credits, which only a human can fix.
- **A marker string** is easily confused with a truncated limit message. claudeloop keeps the legacy
  marker only as a fallback.
- **After a denied question**, the model proceeds on a stated, auditable assumption.

For the full reasoning, see
[rate limits vs. credits](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/rate-limits-and-credits.md)
and
[never blocking on a human](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/never-blocking.md).

## Project status

`claudeloop` ships inside `vibey-engine` 1.0.1, and the commands on this page run today. The milestone
labels (M1 to M5) in the original plan record are history. That file is preserved verbatim, and its
status line predates the commands above.

CI holds its code, with the rest of `vibey-engine`, to 100% line and branch coverage in each of the
enforced layers (`.github/workflows/ci.yml`). It runs on Python 3.12, 3.13 and 3.14. A live suite
(`tests/live/`) exercises the installed console script.

`run` and `resume` log to stderr twice: once as a human-readable stream and once as JSON lines.
`--log-level` controls both. See
[logging and observability](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/logging-and-observability.md).

No Homebrew formula is published for claudeloop. Install it with `vibey-engine`.

## Documentation

The full docs are MkDocs Material sources in the
[`docs/`](https://github.com/the-vibey-project/vibey/tree/develop/docs/claudeloop) directory of the
vibey monorepo. They start at
[`docs/index.md`](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/index.md).
The standalone `claudeloop` Pages site has been retired.

| Page | What it covers |
|---|---|
| [Getting started](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/getting-started/installation.md) | Install, quickstart, configuration |
| [Guides](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/autonomous-runs.md) | Autonomous runs, limits, never blocking, completion detection, logging, chat ops |
| [Architecture](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/architecture/overview.md) | The onion layers, the domain model, the run-loop state machine |
| [Decision records](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/claudeloop/0001-onion-architecture-with-import-linter.md) | Why each hard call was made |
| [Contributing](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/contributing/development.md) | Development setup, testing philosophy, release process |
| [Plans](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/plans/architecture-and-roadmap.md) | The original approved plans this project was built from |
| [Changelog](https://github.com/the-vibey-project/vibey/blob/develop/docs/history/claudeloop-changelog.md) | Release notes |

Changelog entries up to 2026-08 were written by release-please, which vibey ADR-0028 retired.

## Getting help

| I want to... | Go to |
|---|---|
| Read the docs | [`docs/`](https://github.com/the-vibey-project/vibey/tree/develop/docs/claudeloop) |
| Ask a question | [Discussions](https://github.com/the-vibey-project/vibey/discussions) |
| Report a bug or request a feature | [Issues](https://github.com/the-vibey-project/vibey/issues) (use the templates) |
| Report a vulnerability | [SECURITY.md](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md) (private) |

[SUPPORT.md](https://github.com/the-vibey-project/vibey/blob/develop/SUPPORT.md) has the same map.

## Security

By design, this tool bypasses Claude Code's interactive permission prompts, because nobody is there to
answer them. It also handles API credentials. Read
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
| **claudeloop** (this package) | Claude Code (Anthropic) | `claudeloop` |
| [codexloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/codexloop) | OpenAI Codex / GPT | `codexloop` |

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

Local engines that are switched on are preferred first. `cursorloop` and `agyloop` were retired by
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

- [The local backend guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/local-backend.md):
  run claudeloop on your own model for free.
- [The codexloop README](https://github.com/the-vibey-project/vibey/blob/develop/docs/codexloop/README.md):
  the same contract for OpenAI Codex.
- [Rate limits vs. credits](https://github.com/the-vibey-project/vibey/blob/develop/docs/claudeloop/guides/rate-limits-and-credits.md):
  the distinction the whole tool rests on.

## Say it in one line

claudeloop drives Claude Code from a plan to Done without a person at the keyboard. It never
mistakes exhausted credits for a rate limit that will reset.

---

Built by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com) · [more open source](https://vibewithadam.matthewsteinberger.com/open-source)

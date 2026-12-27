# AI coding agents write code fast. Shipping it well still takes an engineer

A coding agent will happily start typing before anyone has said what "done" means. Then you do
the engineering around it: pinning down the requirement, checking the result, re-explaining
everything after a crash, restarting when one vendor's credits run out at 2 a.m.

**vibey is a free and open-source AI principal software engineer:** a copilot for your Claude Code
or Codex session that takes work from the first question to reviewed code, with engineering
discipline instead of AI slop. It questions you until the specification is testable, plans the
work, builds each piece in its own git worktree, runs the checks, repairs what fails, and brings
the result back for your decision.

**Never written code?** You can still read this. *Code* is text files of instructions computers
run; a *coding agent* is a program that writes and edits those files from plain-English requests.
vibey does the engineer's part around it: it asks the questions first, checks the work, and only
interrupts you when a decision is truly yours.

**Start in one sentence.** Install vibey, run `vibey connect`, and tell the session you already
use: "use vibey to build me a mobile app for ordering pizza online".
[Say it in one sentence](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/say-it-in-one-sentence.md) shows each step, including the
two you do in a terminal.

**Who it is for**, in this order ([ADR-0087](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0087-the-six-audiences-in-order.md)):
FOSS developers who already use Claude Code, Codex or a local model and want finished, checked
work rather than one session at a time; freelancers and freelance clients, who need fixed-scope
delivery with budget caps; universities and academia, who can study and cite a working design
([the paper](https://the-vibey-project.github.io/vibey/main/paper/)); governments and their militaries, who can
[keep a record that cannot be quietly rewritten](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/keep-a-tamper-evident-record.md)
([demo](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/demos/government.md)); non-profit organisations and other small
mission-driven teams, who can
[cap what agents spend](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/cap-agent-spending.md) and
[run them on their own hardware](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/run-agents-on-your-own-hardware.md)
([demo](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/demos/non-profit.md)); and industry teams.

<!-- standard-block:install:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** One command installs vibey and gets a new macOS or Linux
> machine ready to run a first project, with a local model installed. About 15 minutes, plus the model
> download of roughly 12 GB.
>
> ```bash
> curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --full
> ```
>
> It installs `uv` and Python if you lack them, then vibey with its hub, PostgreSQL, a local
> database, the RabbitMQ broker (Arch Linux and macOS), Ollama, the default model, and the
> connection to your editors, and ends by running `vibey doctor`. Each step is announced first
> and can be skipped (`VIBEY_FULL_POSTGRES=0`, `VIBEY_FULL_DATABASE=0`,
> `VIBEY_FULL_RABBITMQ=0`, `VIBEY_FULL_OLLAMA=0`, `VIBEY_FULL_MODEL=0`, `VIBEY_FULL_CONNECT=0`).
> On Linux it asks for your sudo password, and on macOS it needs Homebrew. Run it again to repair
> an install.
>
> **Afterwards, these are yours:** add the `export VIBEY_PG_URL=...` and
> `VIBEY_BUS_AMQP_URL=...` lines it prints to your shell profile, keep `vibey surface serve --all`
> running, and require `scram-sha-256` in `pg_hba.conf` (`vibey doctor` says so until you do).
> The default engine is your Claude Code CLI; set `VIBEY_FEATURE_GPTOSSLOOP=1` to use the local
> model. Without `--full`, the same command installs only vibey, and `vibey doctor` lists what is
> missing.
<!-- standard-block:install:end -->

<!-- standard-block:llm-driver:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Four steps make vibey your copilot inside Claude Code: start the
> hub, say where projects live, connect Claude Code, and ask it. About 5 minutes after the install.
>
> 1. **Start the hub** in a terminal where `VIBEY_PG_URL` is exported (the installer printed the
>    line): `vibey hub start`
> 2. **Say where projects live.** Add this to your own `vibey.toml` (macOS:
>    `~/Library/Application Support/vibey/vibey.toml`, Linux: `~/.config/vibey/vibey.toml`):
>    `[hub]` then `projects_root = "~/vibey-projects"`. Without it, starting a project from the
>    LLM is refused.
> 3. **Connect Claude Code** from the folder you will work in:
>    `vibey connect --client claude_code --yes`. It writes `./.mcp.json` there and saves the old
>    file as `.vibey.bak`. Leave out `--client` and it writes the config for every client it knows.
> 4. **Ask.** Run `claude` in that folder, approve the `vibey` server, and type: *Use the vibey
>    tools: list my vibey projects and any open gates, then tell me what each one is waiting on.*
>
> Claude Code gets 19 tools: start a project, start work, pause work, abandon a project, list
> projects, status, a one-call progress digest, gates, answer a gate, queue, ledger, budget,
> lanes, loops, doctor, give a project an input text and list its inputs, and search and fetch
> the web through the hub. The hub refuses it the gates that spend money, including the deployment
> opt-in that asks "deploy or stay local", and its instructions say to abandon a project only after
> you confirm. Codex, Cursor, VS Code, Claude Desktop, Gemini CLI and any ACP client such as Zed
> work the same way through `vibey connect --client <name>` or `vibey acp`.
<!-- standard-block:llm-driver:end -->

Each step, with what to do when it fails:
[say it in one sentence](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/say-it-in-one-sentence.md),
[the install guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md), and
[use vibey from another tool](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-from-an-llm.md).

**What keeps the work from being slop** — each claim links to what proves it:

- **Nothing is built until "done" is written down.** The design interview ends in a specification with testable acceptance criteria that you accept ([phase protocols](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/phase-protocols.md)).
- **Every work item is checked by commands, not by an agent saying so.** An item whose criteria were never checked fails ([`build_verify_handler.py`](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/application/engine/services/build_verify_handler.py)), and the checks run again after the pieces are integrated.
- **A crash loses no job.** A [chaos test](https://github.com/the-vibey-project/vibey/blob/develop/tests/infrastructure/db/test_chaos.py) runs 8 workers through 500 jobs, abandoning claims at random, and passes only if no job is lost or committed twice ([case study](https://github.com/the-vibey-project/vibey/blob/develop/docs/case-studies/how-vibey-survives-a-crashed-agent.md)).
- **The record cannot be quietly rewritten.** The database refuses every update and delete to the ledger ([ADR-0055](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0055-the-ledger-is-append-only-by-the-database.md)); browse a real one in the [ledger explorer](https://the-vibey-project.github.io/vibey/main/explorer/).
- **vibey is held to the same standard.** Eight of its nine layers each need 100% branch coverage ([ADR-0023](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0023-four-layers-four-floors.md)), every hard call is argued in a [decision record](https://github.com/the-vibey-project/vibey/tree/develop/docs/architecture/decisions) (141 ADRs), and releases publish to PyPI through trusted publishing with no stored token.

**Contribute in your first hour.** Clone, `uv sync --extra dev`, run one test, make one small
change: [the first-hour guide](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md#your-first-hour) walks it command by command,
from a [good first issue](https://github.com/the-vibey-project/vibey/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
to your pull request. The project governs itself by written law — start with
[the Constitution](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/constitution.md).

---

[![PyPI](https://img.shields.io/pypi/v/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![PyPI downloads](https://img.shields.io/pypi/dm/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![Python versions](https://img.shields.io/pypi/pyversions/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![CI](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)
[![Docs](https://img.shields.io/badge/docs-read-blue.svg)](https://the-vibey-project.github.io/vibey/main/)
[![Research paper](https://img.shields.io/badge/paper-PDF%20%7C%20HTML-6f42c1.svg)](https://the-vibey-project.github.io/vibey/main/paper.pdf)
[![Book](https://img.shields.io/badge/book-PDF%20%7C%20EPUB-0a7ea4.svg)](https://the-vibey-project.github.io/vibey/main/book.pdf)

**Prefer to read first?** The design is a research paper — [PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf) · [HTML](https://the-vibey-project.github.io/vibey/main/paper/) —
and the whole documentation is a book — [PDF](https://the-vibey-project.github.io/vibey/main/book.pdf) · [EPUB](https://the-vibey-project.github.io/vibey/main/book.epub) · [print](https://the-vibey-project.github.io/vibey/main/book-print.html).

The project and its engine are **vibey** (sub-doctrine 9.e). Its emblem is the krypton atom:
krypton-84, four shells.

## Contents

- [What it does at each stage](#what-it-does-at-each-stage)
- [How it keeps AI slop out](#how-it-keeps-ai-slop-out)
- [Install](#install)
- [Quickstart](#quickstart)
- [Use it from your coding session](#use-it-from-your-coding-session)
- [Limits](#limits)
- [The shape of it](#the-shape-of-it)
- [How it works](#how-it-works)
- [Command reference](#command-reference)
- [Configuration](#configuration)
- [Notifications](#notifications)
- [Telemetry](#telemetry)
- [Questions people ask](#questions-people-ask)
- [Documentation](#documentation)
- [Troubleshooting](#troubleshooting)
- [Upgrading](#upgrading)
- [Formal notes](#formal-notes)
- [Project links](#project-links)
- [Join the community](#join-the-community)
- [Related projects](#related-projects)
- [License](#license)
- [Say it in one line](#say-it-in-one-line)

## What it does at each stage

| Stage | What vibey does | When |
|---|---|---|
| Requirements | Interviews you one question at a time, researches the web, and writes a specification with given/when/then acceptance criteria. The interview does not read your existing code. | Default |
| Visual design | Plans and proposes visuals and waits for you to accept them. The built-in media providers are placeholders. | Opt-in |
| Planning | Splits the specification into work items, each with the commands that verify it. | Default |
| Implementation | Builds each item in its own git worktree, prompted with its acceptance criteria, non-goals and your house rules. | Default |
| Verification and repair | Runs each item's commands, repairs failures on a bounded ladder, and asks you when repair is exhausted. | Default |
| Integration | Merges the items into an integration branch for the cycle and runs the checks again. It does not merge into your main branch. | Default |
| Review | Shows you a demo of the result and waits for you to accept it or ask for changes. | Default |
| Pull request | Opens a draft pull request from the integration branch ([`[publish]`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#publish)). | Opt-in |
| Deployment | Designs, runs and reviews a deployment to OpenStack or Azure. Without `--cloud cli` it is simulated, and it does not yet build your application's image. | Opt-in |
| Release, ticketing, documentation, maintenance | Not stages of the loop. The bundled [`vibey-gh`](https://github.com/the-vibey-project/vibey/blob/develop/docs/gh/README.md) toolset handles versioning, changelogs, merge trains and releases for repositories that adopt it. | Separate |

## How it keeps AI slop out

- **Questions before code.** The interview runs until the specification is precise, and you accept it (`vibey design accept`) before anything is built.
- **Small, isolated pieces.** One work item, one git worktree, one set of acceptance criteria.
- **Checks written with the plan.** Each item carries verification commands. They are written by the planning model, so read them: they are only as good as the plan.
- **Repair, then ask.** A failing item is repaired a bounded number of times and then brought to you, never marked done.
- **Re-checked together.** The same checks run again after integration, and the evidence is recorded on the ledger.
- **Nothing silently lost.** When an engine runs out of credits, a handoff brief moves the work to another engine, and a deterministic gate rejects any brief that drops an open question, decision, assumption or finding ([ADR-0004](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0004-no-loss-gate-on-handoff.md)).
- **You have the last word.** Review is a gate that waits for your recorded answer.
- **A crash loses no job.** Jobs are held under expiring leases. A
  [chaos test](https://github.com/the-vibey-project/vibey/blob/develop/tests/infrastructure/db/test_chaos.py)
  runs 8 workers through 500 jobs, abandoning each claim with probability 0.2, and passes only if no
  job is lost or committed twice ([the case study](https://github.com/the-vibey-project/vibey/blob/develop/docs/case-studies/how-vibey-survives-a-crashed-agent.md)).

## Install

The one-command install is the first block at the top of this page. Every interface, what each one
needs, and how to install it by hand, platform by platform, is in
[the install guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md); the files each release carries are on
[the downloads page](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/downloads.md).

**What you need**

- macOS or Linux. Windows is not supported.
- **PostgreSQL 14 or newer**, which holds the job queue and the ledger. Commands read its connection string from `VIBEY_PG_URL`.
- **RabbitMQ**, at `VIBEY_BUS_AMQP_URL`, or set `VIBEY_SURFACES_TRANSPORT=direct` to do without it.
- **A coding engine.** By default the Claude Code CLI, installed and logged in. Codex, or a local model through Ollama, can be used too.
- The install script fetches `uv` and Python 3.12 itself. Hardware needs are on the [system requirements](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/system-requirements.md) page.

**One install is the whole family.** The `vibey-engine` package puts `vibey`, the four runner
commands and the family's tools on your `PATH` together
([ADR-0037](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0037-one-distribution-one-version.md)).

### Set it up by hand

Use this path if you did not run `--full`, or if one of its steps failed. Each command is safe to
run again; [the manual path](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#without-full-the-manual-path) explains each
one.

```bash
uv tool install 'vibey-engine[hub]'        # vibey, with the hub that vibey serve and vibey mcp need
vibey install --postgres                   # install and start PostgreSQL (Homebrew, pacman, apt or dnf)
vibey install --database                   # the database, its two roles and the migrations
vibey install --rabbitmq                   # the broker (Arch Linux and macOS)
vibey install --model                      # optional: the local model, about 12 GB
vibey connect --client claude_code --yes   # connect your session
vibey doctor                               # what is still missing
```

Require `scram-sha-256` for every connection in `pg_hba.conf`
([`SECURITY.md`](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)); `vibey doctor` says so until you do.

### Local engines, skills and plugins

Local engines are off until you switch them on. `gptossloop` runs the Heretic v2 build of GPT-OSS
20B on your own machine (`VIBEY_FEATURE_GPTOSSLOOP=1`); `qwenloop` runs a Qwen model the same way.
A switched-on local engine is preferred first for BUILD, and a paid engine is then used only when
no local one is eligible:
[switch the local engines on](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/local-models-ollama.md#4-switch-the-local-engines-on).

`vibey new --skills-context-mode inject` adds budgeted context from the bundled skills library to
the work; it is off by default
([skills context](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#skills_context)).

The same repository is a Claude Code plugin marketplace with the 153
skills plugins and vibey-gh's four ([ADR-0034](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0034-one-marketplace-at-the-root.md)):

```text
/plugin marketplace add the-vibey-project/vibey
/plugin install security-principles@vibey
/plugin                                    # browse all 157
```

## Quickstart

The shortest path is [Say it in one sentence](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/say-it-in-one-sentence.md). The steps
below run a first project from a terminal, on the default engine. **This uses your Claude
account**; set a cap, as step 3 does.

1. Open a new terminal, so the variables you saved are read, and check:

   ```bash
   vibey doctor
   ```

2. Use a git repository with at least one commit:

   ```bash
   mkdir -p ~/src/my-app && cd ~/src/my-app
   git init -b main && git commit --allow-empty -m "chore: start my-app"
   ```

3. Create the project and its design interview:

   ```bash
   vibey new my-app --repo ~/src/my-app --intake "A command-line greeter that prints Hello, NAME" --max-cycle-dollars 5
   ```

4. Record the engine's conformance, so BUILD may select it:

   ```bash
   vibey doctor --conformance --record --engine claudeloop
   ```

5. Start a worker. It runs until something needs you:

   ```bash
   vibey worker
   ```

6. In a second terminal, answer what waits on you. `vibey gates` prints each open gate with the
   command that answers it:

   ```bash
   vibey gates
   vibey answer <gate-id> --defaults            # the design interview: accept every default
   vibey design accept <project-id>             # accept the specification
   vibey answer <gate-id> --verdict accept      # the review
   vibey answer <gate-id> --choice local_only   # stay local: done, without deploying
   ```

To stay on your own machine instead, switch the local engine on and use
`vibey worker --provider gptossloop --engines gptossloop`
([local models](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/local-models-ollama.md)). To watch the work, `vibey watch` and
`vibey llm tail`.

## Use it from your coding session

`vibey connect` registers vibey with the tool you already use
([ADR-0100](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0100-host-driven-mcp-interface-and-chat-first-surfaces.md),
[ADR-0101](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0101-the-acp-agent-and-self-installing-services.md)):

| Client | How it connects |
|---|---|
| Claude Code, Claude Desktop, Codex, Cursor, VS Code, Gemini CLI | MCP (`vibey mcp`), 19 tools |
| Zed and other Agent Client Protocol editors | ACP (`vibey acp`) |

You direct vibey from your session; the building itself runs in separate engine sessions, each in
its own git worktree, so your session stays free. Every call goes through the hub as a scoped
`agent` principal that may view, answer and run, but never spend.
[Use vibey from another tool](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-from-an-llm.md) covers every client, the tools,
and what is refused.

## Limits

- It works beside Claude Code and Codex and drives them; it does not replace them.
- From chat, vibey can only start a project in a new folder under `[hub] projects_root`. For a repository you already have, use `vibey new --repo`.
- Accepting the specification is a terminal step (`vibey design accept`).
- Spend is uncapped unless you set `--max-cycle-dollars` or `--max-cycle-turns`.
- From chat, vibey cannot answer spending gates, including the "deploy or stay local" opt-in ([`SECURITY.md`](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)).
- The full pipeline was validated live on an earlier engine pool ([greeter runbook](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/greeter-live-demo.md)); that run has not been repeated on today's engines.

## The shape of it

```
  DELIVERY STAGE SET
  INTAKE → ① DESIGN ──┬─ no ───────────────→ ② BUILD ⇄ ③ REVIEW
             ▲        │                       autonomous / interactive
             │        └─ yes → [VISUAL DESIGN]
             │                  interactive, media generation + confirmation
             │                            │ visual-ready
             │                            └──────────────→ ② BUILD
             │
             └─ loop-back from ② BUILD or ③ REVIEW: a finding needs clarification

  ③ REVIEW ── no deployment ─────────────────────────────→ DONE (local)
       │ opt in
       ▼
  DEPLOYMENT STAGE SET
  ④ DEPLOY DESIGN → ⑤ DEPLOY EXECUTE → ⑥ DEPLOY REVIEW → DONE (deployed)
       interactive       autonomous          interactive
             ▲                 ▲                    │
             └─────────────────┴────────────────────┘
                  ⑥ can also route a defect back to ①, ②, or ③
```

**The six phases** — ① Design · ② Build · ③ Review · ④ Deploy Design ·
⑤ Deploy Execute · ⑥ Deploy Review. The circled numbers above are these;
**bold** below means the phase talks to you.

**① Design** → ② Build → **③ Review** → **④ Deploy Design** → ⑤ Deploy Execute → **⑥ Deploy Review**

Phases 1, 3, 4, and 6 talk to you. The optional Visual Design stage also talks to
you and cannot hand work to BUILD until every planned visual is accepted or you
explicitly waive the stage. Phases 2 and 5 run unattended, survive rate-limit
windows and credit exhaustion, and rotate eligible engines/providers when one
runs dry. Phase 3 asks whether to deploy; "no" is a successful local completion.
Phase 6 accepts a successful deployment, requests changed deployment details in
Phase 4, retries an unambiguous deployment in Phase 5, or routes an application
defect back to the appropriate delivery phase.

## How it works

Underneath the copilot is an orchestrator that keeps its state in PostgreSQL. It runs the
six phases above, and each job goes to one engine.

```
  you ──► your session over MCP/ACP (through the hub) · vibey CLI
            │ answers to gates               ▲ questions, reviews, budget parks
            ▼                                │
  ┌─────────────────────── vibey conductor ───────────────────────┐
  │  six-phase machine  ·  human gates  ·  budget brake  ·  handoff │
  └──────────┬────────────────────────────────────┬────────────────┘
             │ claims jobs under leases            │ appends events
             ▼                                     ▼
   PostgreSQL job queue                 append-only ledger in PostgreSQL
   (FOR UPDATE SKIP LOCKED)             (no update, no delete; hash-chained)
             │
             ▼ one engine per job
   claudeloop · codexloop                          paid, the default
   gptossloop · qwenloop                           local, preferred when switched on
             │
             ▼
   one git worktree per work item ──► an integration branch in your repository
```

A question for you parks its job instead of blocking a worker
([ADR-0009](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0009-human-gates-are-parked-jobs.md)). Workers hold jobs
under leases that expire if they die. The [architecture map](https://github.com/the-vibey-project/vibey/blob/develop/docs/project.mmd) shows every layer.

| | |
|---|---|
| Language | Python 3.12+ |
| Queue | PostgreSQL 14 to 18 (`FOR UPDATE SKIP LOCKED`) |
| Engines | `claudeloop` (default) and `codexloop`; opt-in local `gptossloop` and `qwenloop`; `claudeloop-local` only when declared in `[engines].enabled` |
| State directory | `.vibey/` |
| Environment prefix | `VIBEY_` |

## Command reference

Every command, subcommand, flag and default is in the [CLI reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/cli.md),
and `vibey explain <code>` explains any error code. The ones you meet first: `vibey doctor`,
`vibey new`, `vibey worker`, `vibey gates`, `vibey answer`, `vibey projects`, `vibey status`,
`vibey watch` and `vibey hub start`. `vibey -v` prints the version; verbose output is `-d`.

## Configuration

`vibey.toml` is optional: with none, every default applies. vibey reads it from three places and
never merges them: your own file in your configuration folder, which holds the powers (`[hub]`,
`[web]`, `[loops]`, `[inputs]`, `[acp]`); this folder's `./vibey.toml`; and the project's own. A
file that is not your own may only narrow what yours grants. Not every table is read yet, so find
yours in [Where each table is read](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#what-is-read-at-runtime-today).
The full schema is the [configuration reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md).

## Notifications

vibey can tell you when a gate opens and when a project changes phase: in the ACP chat and
`vibey gates`, and by signed webhook, messaging, email or SMS. It is off by default; set
`[notifications] enabled = true` in the repository's `vibey.toml`
([keys](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#notifications)).

## Telemetry

Workers record job spans, queue latency, phase duration, engine selections, handoff failures and
cost in an in-process recorder. `[telemetry.otlp]` also exports them to an OTLP collector;
`[telemetry] enabled = false` turns recording off for a project
([`[telemetry]`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#telemetry)).

## Questions people ask

### What is vibey?

A free and open-source AI principal software engineer that you direct from Claude Code, Codex or
your editor. It interviews you, writes a testable specification, plans, builds, checks, repairs
and brings the result back for your decision. It is written in Python, MIT-licensed, and runs on
macOS and Linux.

### Does vibey replace Claude Code or Codex?

No. It works with them: your session directs it, and by default it builds with the Claude Code CLI
or Codex ([ADR-0001](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0001-orchestrate-do-not-reimplement.md)). It adds
what a single session does not have: a durable queue, a shared ledger, gates that wait for you,
budget caps, and rotation between engines.

### What happens if an agent crashes mid-task?

Its job is not lost. A worker holds each job under a lease it must keep renewing; when the worker
dies the lease runs out and another worker picks the job up. A late commit from the dead worker is
refused. Because every question and decision is in the ledger, the next engine starts from the
same place ([case study](https://github.com/the-vibey-project/vibey/blob/develop/docs/case-studies/how-vibey-survives-a-crashed-agent.md)).

### Can vibey run without sending code to a cloud model?

Yes, if you choose it. The default engine sends code to a cloud model. To keep every model call on
your machine, switch the local engine on and allow only it:

```bash
VIBEY_FEATURE_GPTOSSLOOP=1 vibey worker --provider gptossloop --engines gptossloop
```

That is not the same as no network: design research searches the web, through a local SearXNG
first, and records each search on the ledger
([ADR-0102](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0102-local-first-search-and-a-provisioned-searxng.md)).

### How does vibey keep an audit trail?

Questions, answers, decisions, handoffs, costs and phase changes are appended to a ledger in
PostgreSQL. The database refuses to update or delete a ledger row, and a SHA-256 hash chain makes
any edit detectable. `vibey ledger show` reads it, and `vibey ledger export` publishes a redacted
projection ([what gets published](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/ledger-publication.md)).

### Where does a person stay in control?

At the gates: the design interview and accepting the specification, the review, both interactive
deployment phases, a tripped budget cap, a repair that keeps failing, and publishing. `vibey gates`
lists what is open. Nothing is deployed unless you opt in.

### How do I start contributing?

Follow [your first hour](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md#your-first-hour): clone, install with uv, run a first
test, make one small change, and open a pull request into `develop`. Questions are welcome on
[Discord](https://discord.gg/Qvu8aYnVS) and in
[Discussions](https://github.com/the-vibey-project/vibey/discussions).

## Documentation

| Document | What's in it |
|---|---|
| [Install guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md) | Install, reinstall and remove, platform by platform |
| [Say it in one sentence](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/say-it-in-one-sentence.md) | From install to reviewed work, from your own session |
| [Use vibey from another tool](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-from-an-llm.md) | The MCP and ACP clients: setup, tools, and what they are refused |
| [Drive a project](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-a-project.md) | Start, watch, pause, resume and abandon |
| [What do you want to do?](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/index.md) | Six outcome guides, each with commands, evidence and limits |
| [Local models on Ollama](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/local-models-ollama.md) | The local engines, research, and running unattended |
| [CLI reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/cli.md) | Every command, flag and default |
| [Configuration reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md) | The full `vibey.toml` schema |
| [Hub API](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/hub-api.md) | The HTTP API every editor, assistant and agent reaches |
| [Error codes](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/errors.md) | Every error code, its cause and what to do |
| [System requirements](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/system-requirements.md) | Hardware, software and network needs |
| [Host health](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/host-health.md) | The machine vibey runs on, measured weekly |
| [Host optimization](https://github.com/the-vibey-project/vibey/blob/develop/docs/runbooks/host-optimization.md) | Its memory and SSD-write budget and tuning plan |
| [Kubernetes guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/kubernetes.md) | Container, Helm chart and autoscaling |
| [Greeter live-demo runbook](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/greeter-live-demo.md) | A full paid run, end to end |
| [What gets published](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/ledger-publication.md) | What `vibey ledger export` publishes and withholds |
| [How vibey survives a crashed agent](https://github.com/the-vibey-project/vibey/blob/develop/docs/case-studies/how-vibey-survives-a-crashed-agent.md) | A case study of the lease-and-ledger design |
| [Convergence-Driven Development](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/convergence-driven-development.md) | The development loop the project is built by |
| [The biological philosophy](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/biological-philosophy.md) | The lens behind it, and its evidence |
| [Research paper](https://the-vibey-project.github.io/vibey/main/paper/) · [PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf) | *Ledger-Mediated Orchestration*: the ledger invariant, the no-loss gate, the capacity taxonomy and the release calculus |
| [The book](https://the-vibey-project.github.io/vibey/main/book.pdf) · [EPUB](https://the-vibey-project.github.io/vibey/main/book.epub) · [print HTML](https://the-vibey-project.github.io/vibey/main/book-print.html) | Every page of the documentation site, in reading order |
| [Architecture map](https://github.com/the-vibey-project/vibey/blob/develop/docs/project.mmd) | A diagram of the layers, phases, data flow and release channels |
| [Architecture & roadmap](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/architecture-and-roadmap.md) | The original master design (planning notes; check against the code) |
| [Domain model](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/domain-model.md) | Value objects and invariants (planning notes) |
| [Data model](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/data-model.md) | PostgreSQL schema and queue semantics (planning notes) |
| [Handoff protocol](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/handoff-protocol.md) | The ledger, the envelope and the no-loss gate |
| [Rotation & engines](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/rotation-and-engines.md) | Capabilities, effort and weighted round robin |
| [Phase protocols](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/phase-protocols.md) | What each phase does, turn by turn |
| [Implementation plan](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/implementation-plan.md) | The milestone breakdown |
| [Expansion runbooks](https://github.com/the-vibey-project/vibey/tree/develop/docs/runbooks/expansion) | Plans for further work, not current features |
| [CLAUDE.md](https://github.com/the-vibey-project/vibey/blob/develop/CLAUDE.md) | The facts every coding agent working on vibey loads first |
| [Decision records](https://github.com/the-vibey-project/vibey/tree/develop/docs/architecture/decisions) | Why each hard call was made (141 ADRs) |

## Troubleshooting

- **Installing, and what `vibey doctor` says**: see [the install guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#when-it-goes-wrong) and [reading `vibey doctor`](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#read-what-vibey-doctor-says).
- **A project that does not move**: a waiting gate, an engine with no recorded conformance, jobs left `leased` after a crash, or a tripped budget cap. See [Drive a project](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-a-project.md#when-it-goes-wrong).
- **The local model**: see [Local models on Ollama](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/local-models-ollama.md#when-it-goes-wrong).
- **An error code**: `vibey explain E0040` ([error codes](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/errors.md)). Kubernetes has [its own section](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/kubernetes.md#troubleshooting).

## Upgrading

Read the [changelog](https://github.com/the-vibey-project/vibey/blob/develop/CHANGELOG.md) before upgrading, then run the install command again.
[Reinstall or upgrade](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#reinstall-or-upgrade) says what else to know. The
version line was renumbered before 1.0: releases 0.3.0 and 0.4.0 came after an earlier 4.6.0.

## Formal notes

Work items form a queue $Q$ in PostgreSQL; workers claim with `SELECT ... FOR UPDATE SKIP LOCKED`,
so at most one worker holds an item at any instant. The conductor is a six-phase state machine
$\Sigma = \langle D, B, R, D_d, D_e, D_r \rangle$ with human gates at $\{D, R, D_d, D_r\}$. Engine
handoff re-derives session context from the ledger alone, so running out of one vendor's credits
is a scheduling event, not a loss of state: $\text{state}(t) = f(\text{ledger}_{\leq t})$. The full
treatment is the [research paper](https://the-vibey-project.github.io/vibey/main/paper/) ([source](https://github.com/the-vibey-project/vibey/blob/develop/docs/paper.md)).

## Project links

| | |
|---|---|
| Contributing | [CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md) |
| Security policy | [SECURITY.md](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md) |
| Getting help | [SUPPORT.md](https://github.com/the-vibey-project/vibey/blob/develop/SUPPORT.md) |
| Code of Conduct | [CODE_OF_CONDUCT.md](https://github.com/the-vibey-project/vibey/blob/develop/CODE_OF_CONDUCT.md) |
| Changelog | [CHANGELOG.md](https://github.com/the-vibey-project/vibey/blob/develop/CHANGELOG.md) |
| Governing law | [Doctrines](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/doctrines.md) |
| Constitution | [constitution.md](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/constitution.md) |
| Community | [Discord](https://discord.gg/Qvu8aYnVS) · [Join me](https://vibewithadam.matthewsteinberger.com/join-me) |

## Join the community

vibey is free and open-source software, built in the open. Come and say hello on
[Discord](https://discord.gg/Qvu8aYnVS), and read
[how to join me](https://vibewithadam.matthewsteinberger.com/join-me). Questions, critiques and
pull requests are all welcome.

## Related projects

These live in this repository as contexts of one package (`src/vibey/<layer>/<context>/`,
ADR-0115) and all ship inside the one `vibey-engine` distribution (ADR-0037).

| Project | Source | What it is |
|---|---|---|
| claudeloop | [`src/vibey/domain/claudeloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/claudeloop) | Autonomous Claude Code session runner |
| codexloop | [`src/vibey/domain/codexloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/codexloop) | The same design on OpenAI Codex |
| qwenloop (the `gptossloop` and `qwenloop` commands) | [`src/vibey/domain/qwenloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/qwenloop) | The same design on a local model over Ollama, llama.cpp or vLLM |
| vibey-runners-common | [`src/vibey/capabilities/runners`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/capabilities/runners) | The code the runners share |
| vibey-skills | [`plugins`](https://github.com/the-vibey-project/vibey/tree/develop/plugins) | The Agent Skills marketplace and its context packets |
| vibey-gh | [`src/vibey/infrastructure/gh`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/gh) | Provenance, version bumps, merge train and releases |
| vibey-bootstrap | [`src/vibey/infrastructure/bootstrap`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/bootstrap) | Azure App Configuration, Key Vault and App Insights integration |

## License

[MIT](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE) © [Adam Matthew Steinberger](https://github.com/adammatthewsteinberger)

## Say it in one line

vibey is a free, open-source AI principal software engineer for your Claude Code or Codex
session: it asks first, builds in isolation, checks its work and leaves the last word to you.

**Your next step**: install it and tell your session what to build.

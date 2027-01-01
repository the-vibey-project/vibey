# AI coding agents write code fast. Shipping it well still takes an engineer

A coding agent starts typing before anyone has said what "done" means. The engineering is left to
you. You pin down the requirement, check the result, and explain it all again after a crash. When
one vendor's credits run out at 2 a.m., you start over.

**vibey is a free and open-source AI principal software engineer:** a copilot for your [Claude Code](https://docs.claude.com/en/docs/claude-code/overview)
or [Codex](https://developers.openai.com/codex/cli/reference) session. It takes work from the first question to reviewed code, with engineering
discipline instead of AI slop.

vibey asks you questions until the specification can be tested. Then it plans the work, builds each
piece separately and runs the checks. It repairs what fails and brings the result back for your
decision.

**Never written code?** You can still read this. *Code* is a set of written instructions that a
computer runs. A *coding agent* is a program that writes and edits code from plain-English requests.
vibey does the engineer's part around that agent.

<!-- standard-block:install:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** One command gets a new macOS or Linux machine ready for a first
> project, with a local model installed. Allow about 15 minutes, plus a model download of roughly
> 12 GB.
>
> ```bash
> curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --full
> ```
>
> - **Before:** install Claude Code and log in, because vibey builds with it by default. macOS also
>   needs Homebrew.
> - **During:** each step is named before it runs. Linux asks for your sudo password.
> - **After:** copy the `export` lines it prints into your shell profile (`~/.zshrc` or `~/.bashrc`).
>   On Linux other than Arch, setting up RabbitMQ is left to you.
<!-- standard-block:install:end -->

**Who it is for**

- **Open-source developers** who use Claude Code, Codex or a local model and want finished, checked
  work.
- **Freelancers and their clients** who need fixed-scope delivery with a spending cap.
- **Universities and academia** that want a working design to
  [study and cite](https://the-vibey-project.github.io/vibey/main/paper/).
- **Governments and their militaries** that need
  [a record nobody can quietly rewrite](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/keep-a-tamper-evident-record.md)
  ([demo](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/demos/government.md)).
- **Non-profits and other small mission-driven teams** that want to
  [cap what agents spend](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/cap-agent-spending.md)
  or [run them on their own hardware](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/run-agents-on-your-own-hardware.md)
  ([demo](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/demos/non-profit.md)).
- **Industry teams** that want several workers on one queue, or a
  [Kubernetes](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/kubernetes.md) setup.

<!-- standard-block:llm-driver:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Four steps make vibey your copilot inside Claude Code. They take
> about 5 minutes once vibey is installed.
>
> 1. **Say where projects live.** Add these lines to your own `vibey.toml`, or create it:
>
>    ```toml
>    [hub]
>    projects_root = "~/vibey-projects"
>    ```
>
>    On macOS the file is `~/Library/Application Support/vibey/vibey.toml`. On Linux it is
>    `~/.config/vibey/vibey.toml`.
> 2. **Start the hub**, vibey's local service: `vibey hub start`. Use a new terminal, so it sees the
>    `export` lines from the install.
> 3. **Connect Claude Code** from the folder you will work in:
>    `vibey connect --client claude_code --yes`
> 4. **Ask.** Run `claude` in that folder, approve the `vibey` server, and type: *Use the vibey
>    tools: list my vibey projects and any open gates, then tell me what each one is waiting on.*
>    A gate is a question that waits for your answer.
<!-- standard-block:llm-driver:end -->

After that, one sentence starts a project: "use vibey to build me a mobile app for ordering pizza
online". [Say it in one sentence](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/say-it-in-one-sentence.md)
shows every step and what to do when one fails, from the first question to accepting the design in a
terminal.

**Building uses your Claude account and has no
spending cap until you set one** ([how to set it](#limits)).

**What keeps the work from being slop**

Each claim links to its proof.

- **"Done" is written down first.** Nothing is built until you accept a specification with testable
  criteria ([phase protocols](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/phase-protocols.md)).
- **Commands check the work.** An agent's word is not enough. An item whose criteria were never
  checked fails ([the code](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/application/engine/services/build_verify_handler.py)).
- **A crash loses no job.** A [chaos test](https://github.com/the-vibey-project/vibey/blob/develop/tests/infrastructure/db/test_chaos.py)
  runs 8 workers through 500 jobs and abandons each claim with probability 0.2. It passes only if
  no job is lost or committed twice.
- **The record cannot be quietly rewritten.** The database refuses every update and delete to it
  ([ADR-0055](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0055-the-ledger-is-append-only-by-the-database.md)).
  You can [browse a real one](https://the-vibey-project.github.io/vibey/main/explorer/).
- **vibey meets the same standard.** Eight of its nine layers need 100% branch coverage
  ([ADR-0023](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0023-four-layers-four-floors.md)).
  Every hard call has a [decision record](https://github.com/the-vibey-project/vibey/tree/develop/docs/architecture/decisions) (146 ADRs).

**Want to change vibey itself?** [Your first hour](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md#your-first-hour)
goes from clone to pull request. The project runs on written law, starting with
[the Constitution](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/constitution.md).

[![PyPI](https://img.shields.io/pypi/v/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![Python versions](https://img.shields.io/pypi/pyversions/vibey-engine)](https://pypi.org/project/vibey-engine/)
[![CI](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)

## Contents

- [What it does at each stage](#what-it-does-at-each-stage)
- [Limits](#limits)
- [Install](#install)
- [Quickstart](#quickstart)
- [Use it from your coding session](#use-it-from-your-coding-session)
- [How it works](#how-it-works)
- [The shape of it](#the-shape-of-it)
- [Commands and settings](#commands-and-settings)
- [Questions people ask](#questions-people-ask)
- [Troubleshooting and upgrading](#troubleshooting-and-upgrading)
- [Documentation](#documentation)
- [Community and license](#community-and-license)
- [Say it in one line](#say-it-in-one-line)

## What it does at each stage

**On by default**

1. **Requirements.** vibey interviews you in seven short stages and researches the web. It writes a
   specification with acceptance criteria. The interview does not read your existing code.
2. **Planning.** It splits the specification into work items. Each item gets commands that verify
   it. The planning model writes those commands, so read them: they are only as good as the plan.
3. **Implementation.** It builds each item in its own git worktree, a separate copy of your files.
4. **Verification and repair.** It runs each item's commands and repairs failures a limited number
   of times. If repair runs out, it asks you. A failing item is never marked done.
5. **Integration.** It merges the items into one integration branch and runs the checks again. It
   never merges into your main branch.
6. **Review.** It shows you a demo and waits for your answer: accept it or ask for changes.

**Only if you switch it on**

- **Visual design.** It proposes visuals and waits for you to accept them. The built-in image and
  media providers are placeholders.
- **Pull request.** It opens a draft from the integration branch
  ([`[publish]`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#publish)).
- **Deployment.** It designs, runs and reviews a deployment to OpenStack or Azure. The deployment is
  simulated unless you pass `--cloud cli`. It does not yet build your application's image.

**Separate from the loop.** [`vibey-gh`](https://github.com/the-vibey-project/vibey/blob/develop/docs/gh/README.md)
handles versions, changelogs, merges and releases for repositories that adopt it.

## Limits

- vibey works beside Claude Code and Codex and drives them. It does not replace them.
- **Spending has no cap until you set one.**
  - In a terminal, add `--max-cycle-dollars` or `--max-cycle-turns` to `vibey new`.
  - From chat, run `vibey budget set PROJECT_ID --max-cycle-dollars 5` before you accept the design,
    because building starts then.
  - The cap covers one cycle, from design to review. If you ask for changes at review, a new cycle
    starts and the cap starts again.
  - vibey checks the cap before each build session, so a session already running can go past it.
    Design and planning have their own limits ([how the cap works](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/cap-agent-spending.md)).
- Windows is not supported.
- From chat, vibey can start a project only in a new folder under `projects_root`. For a repository
  you already have, use `vibey new --repo`.
- You accept the specification in a terminal, with `vibey design accept`. Chat cannot do it.
- From chat, vibey cannot answer questions that spend money. That includes the choice to deploy
  ([`SECURITY.md`](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)).
- The full pipeline ran live on an earlier set of engines
  ([greeter runbook](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/greeter-live-demo.md)).
  That run has not been repeated on today's engines.

## Install

The one-command install is at the top of this page. You can run it again to repair an install. To
install only vibey, leave out `--full`, and `vibey doctor` will list what is missing.

**What you need**

- macOS or Linux.
- **PostgreSQL 14 or newer.** It holds the job queue and the record. vibey finds it through
  `VIBEY_PG_URL`.
- **RabbitMQ**, a message broker, at `VIBEY_BUS_AMQP_URL`. To do without it, set
  `VIBEY_SURFACES_TRANSPORT=direct`.
- **A coding engine.** The default is the Claude Code CLI, installed and logged in. Codex or a local
  model also works.

With `--full`, the installer sets up `uv`, Python 3.12, PostgreSQL and the local model for you. It
sets up RabbitMQ on macOS and Arch Linux; on other systems, provide one or use the setting above.
Check your hardware against the
[system requirements](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/system-requirements.md).

**What stays yours**

- Keep the printed `VIBEY_PG_URL` and `VIBEY_BUS_AMQP_URL` lines in your shell profile.
- Keep `vibey surface serve --all` running. It runs the helpers that vibey reaches through RabbitMQ.
  With `VIBEY_SURFACES_TRANSPORT=direct` you do not need it.
- Require `scram-sha-256` in PostgreSQL's `pg_hba.conf`. `vibey doctor` reminds you until you do.

[The install guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md)
covers skipping steps, installing by hand, upgrading and removing vibey. Release files are on
[the downloads page](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/downloads.md).

### Run on a local model

The installer downloads a local model but leaves it off. Once you switch it on, build work goes to it
first, and a paid engine builds only when no local one can take the job. Design and planning stay on
the paid engine unless you also pass `--provider gptossloop`.

- `gptossloop` runs the Heretic v2 build of GPT-OSS 20B. Turn it on with
  `VIBEY_FEATURE_GPTOSSLOOP=1`.
- `qwenloop` runs a Qwen model the same way.

[Switch the local engines on](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/local-models-ollama.md#4-switch-the-local-engines-on)
has the steps.

### Add skills to Claude Code

This repository is also a Claude Code plugin marketplace. It holds the 153
skills plugins and four from vibey-gh ([ADR-0034](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0034-one-marketplace-at-the-root.md)).

```text
/plugin marketplace add the-vibey-project/vibey
/plugin install security-principles@vibey
/plugin          # browse all 157
```

To feed those skills into vibey's own builds, use `vibey new --skills-context-mode inject`. It is
off by default
([settings](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#skills_context)).

## Quickstart

This runs a first project from a terminal on the default engine. **It uses your Claude account**, so
step 3 sets a spending cap.

1. Open a new terminal and check the install:

   ```bash
   vibey doctor
   ```

2. Make a git repository with one commit:

   ```bash
   mkdir -p ~/src/my-app && cd ~/src/my-app
   git init -b main
   git commit --allow-empty -m "chore: start my-app"
   ```

3. Create the project. This opens its design interview:

   ```bash
   vibey new my-app --repo ~/src/my-app \
     --intake "A command-line greeter that prints Hello, NAME" \
     --max-cycle-dollars 5
   ```

4. Test the engine and record the result, so vibey may build with it:

   ```bash
   vibey doctor --conformance --record \
     --engine claudeloop
   ```

5. Start a worker and leave it running. It works through the queue and waits when you are needed:

   ```bash
   vibey worker
   ```

6. In a second terminal, see what is waiting for you:

   ```bash
   vibey gates
   ```

   A *gate* is a question that pauses the work until you answer. Each one is printed with its id and
   the command that answers it.

7. Answer as the work reaches you, in this order:

   ```bash
   # The interview has seven stages. Repeat for each.
   # Give your own answers:
   vibey answer <gate-id> <question-id>="your answer"
   # Or accept the suggested ones:
   vibey answer <gate-id> --defaults
   # Accept the finished specification:
   vibey design accept <project-id>
   # Accept the result at review:
   vibey answer <gate-id> --verdict accept
   # Skip deployment, and finish:
   vibey answer <gate-id> --choice local_only
   ```

   `vibey projects` prints the project id. A spending cap or a failing repair can add a gate.

To watch the work, run `vibey watch` or `vibey llm tail`. To build on your own machine, switch the
local engine on, then use these two commands in steps 4 and 5:

```bash
vibey doctor --conformance --record \
  --engine gptossloop
vibey worker --provider gptossloop --engines gptossloop
```

## Use it from your coding session

`vibey connect` adds vibey to the tool you already use.

- **Claude Code, Claude Desktop, Codex, Cursor, VS Code and Gemini CLI** connect over MCP, a
  standard way to give an assistant tools. They get 19 tools.
- **Zed and other Agent Client Protocol editors** connect with `vibey acp`.

You direct vibey from your session. The building runs in separate engine sessions, so yours stays
free. Your session may look, answer, start, pause and abandon work. It may not answer a question that
spends money. Building uses your paid engine, so [set a cap](#limits) before you accept the design.

[Use vibey from another tool](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-from-an-llm.md)
lists every client, every tool and what is refused.

### Build on it from your own program

You do not need to write Python. A client library starts projects, answers questions and follows progress
from [TypeScript or JavaScript](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-typescript.md), [Rust](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-rust.md), or
[C and C++](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-c-and-cpp.md). Each has the same permissions as your chat session, so it cannot
spend money either. They are not on npm or crates.io yet: each guide builds from a clone.

## How it works

Underneath the copilot is an orchestrator that keeps its state in PostgreSQL.

1. **You ask.** Your request arrives from your session or from the `vibey` command.
2. **vibey queues jobs.** Each job goes to one engine: `claudeloop` or `codexloop`, which are paid,
   or a local one you switched on.
3. **A worker takes a job on a lease.** A lease is a claim that expires unless the worker keeps
   renewing it. If the worker dies, another one picks the job up.
4. **The engine builds in its own worktree.** Finished items meet on an integration branch in your
   repository.
5. **The ledger keeps the record.** It holds the questions, answers, decisions, handoffs, costs and
   phase changes. Rows can be added but never changed.
6. **Questions wait for you.** A question parks its own job and leaves the worker free
   ([ADR-0009](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0009-human-gates-are-parked-jobs.md)).

The [architecture map](https://github.com/the-vibey-project/vibey/blob/develop/docs/project.mmd) shows
every layer. The [research paper](https://the-vibey-project.github.io/vibey/main/paper/) has the
formal treatment.

## The shape of it

```
INTAKE
  │
① DESIGN ───── optional ────→ VISUAL DESIGN
  │                                │
② BUILD ←──────────────────────────┘
  │
③ REVIEW ───── stay local ──→ DONE
  │
  │  only if you opt in
  │
④ DEPLOY DESIGN
  │
⑤ DEPLOY EXECUTE
  │
⑥ DEPLOY REVIEW ────────────→ DONE

Work can also go back:
③ to ①         a change needs more questions
③ to ②         every change is already clear
⑥ to ④ or ⑤    the deployment needs work
⑥ to ①         the application has a defect
```

**The six phases** are ① Design, ② Build, ③ Review, ④ Deploy Design, ⑤ Deploy Execute and
⑥ Deploy Review. In the next line, **bold** marks the phases that need you.

**① Design** → ② Build → **③ Review** → **④ Deploy Design** → ⑤ Deploy Execute → **⑥ Deploy Review**

Phases 1, 3, 4, and 6 talk to you. So does the optional Visual Design stage. It holds back the build
until you accept every planned visual or waive the stage.

Phases 2 and 5 run unattended. Phase 2 waits out rate limits and switches engines when one runs out
of credit. Phase 5 uses no engine, and a failure there comes to you in phase 6.

Phase 3 asks whether to deploy. Answering "no" is a successful finish.

## Commands and settings

These are the commands you meet first:

- `vibey doctor` checks the install.
- `vibey new` creates a project.
- `vibey worker` does the work.
- `vibey gates` and `vibey answer` handle what waits for you.
- `vibey projects`, `vibey status` and `vibey watch` show progress.
- `vibey explain <code>` explains an error code.

The [CLI reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/cli.md) has
every command, flag and default.

**Settings are optional.** vibey reads `vibey.toml` from your own configuration folder, the current
folder and the project. A file that is not your own can only narrow what yours allows. Not every
table is read yet, so check
[where each table is read](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#what-is-read-at-runtime-today).

**Notifications are off by default.** Turn them on to hear about new gates and phase changes by
webhook, message, email or SMS
([`[notifications]`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#notifications)).

**Telemetry stays in the vibey process** unless you export it to your own collector. You can also
turn it off
([`[telemetry]`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md#telemetry)).

## Questions people ask

### Does vibey replace Claude Code or Codex?

No. Your session directs vibey, and by default vibey builds with the Claude Code CLI or Codex
([ADR-0001](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0001-orchestrate-do-not-reimplement.md)).
It adds what a single session lacks: a lasting queue, a shared record, questions that wait for you,
spending caps and a switch between engines.

### What happens if an agent crashes mid-task?

Its job is not lost. The dead worker's lease runs out and another worker takes the job. If the dead
worker comes back and tries to commit late, it is refused. The next engine reads the ledger and
starts from the same place
([case study](https://github.com/the-vibey-project/vibey/blob/develop/docs/case-studies/how-vibey-survives-a-crashed-agent.md)).

### What happens when an engine runs out of credits?

vibey writes a handoff brief and moves the work to another engine. A fixed check rejects any brief
that drops an open question, decision, assumption or finding
([ADR-0004](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0004-no-loss-gate-on-handoff.md)).

### Can vibey run without sending code to a cloud model?

Yes, if you choose it. The default engine sends code to a cloud model. To keep every model call on
your machine, switch the local engine on and allow only that one:

```bash
export VIBEY_FEATURE_GPTOSSLOOP=1
vibey doctor --conformance --record \
  --engine gptossloop
vibey worker --provider gptossloop --engines gptossloop
```

This still uses the network, because design research searches the web. It tries a local search engine
first and records each search on the ledger
([ADR-0102](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0102-local-first-search-and-a-provisioned-searxng.md)).

### How does vibey keep an audit trail?

The database refuses to change or delete a ledger row. A SHA-256 hash chain also makes any edit
detectable. Read the ledger with `vibey ledger show`. Publish a redacted copy with
`vibey ledger export`
([what gets published](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/ledger-publication.md)).

### Where does a person stay in control?

At the gates. By default, vibey waits for you at these points:

- the design interview and the finished specification
- the review
- both interactive deployment phases
- a spending cap that has been reached
- a repair that keeps failing
- publishing

You can answer some of these ahead of time, for example with `vibey worker --auto-accept-review`. Nothing is
deployed unless you opt in.

## Troubleshooting and upgrading

- **Install problems:** see [when it goes wrong](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#when-it-goes-wrong)
  and [how to read `vibey doctor`](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#read-what-vibey-doctor-says).
- **A project that does not move:** look for a waiting gate, an engine with no recorded test, a job
  left behind by a crash, or a spending cap that was reached.
  [Drive a project](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-a-project.md#when-it-goes-wrong) covers each one.
- **Local model problems:** see [local models on Ollama](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/local-models-ollama.md#when-it-goes-wrong).
- **An error code:** run `vibey explain E0040` with your code, or look it up in
  [error codes](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/errors.md).

To upgrade, read the [changelog](https://github.com/the-vibey-project/vibey/blob/develop/CHANGELOG.md)
and run the install command again. Version numbers restarted before 1.0, so 1.0.1 is newer than 4.6.0
([upgrade notes](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md#reinstall-or-upgrade)).

## Documentation

**Start here**

- [Say it in one sentence](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/say-it-in-one-sentence.md): from install to reviewed work
- [Drive a project](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/drive-a-project.md): start, watch, pause, resume and abandon
- [What do you want to do?](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/index.md): six guides, each for one outcome
- [Kubernetes guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/kubernetes.md): container, Helm chart and autoscaling

**Look things up**

- [CLI reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/cli.md)
- [Configuration reference](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/configuration.md)
- [Hub API](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/hub-api.md)

**Understand the design**

- [Phase protocols](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/phase-protocols.md): what each phase does, turn by turn
- [Handoff protocol](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/handoff-protocol.md): how work moves between engines
- [Decision records](https://github.com/the-vibey-project/vibey/tree/develop/docs/architecture/decisions): why each hard call was made
- The research paper, *Ledger-Mediated Orchestration*: [web](https://the-vibey-project.github.io/vibey/main/paper/) or
  [PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf)

Everything else is on [the documentation site](https://the-vibey-project.github.io/vibey/main/). It is
also one book: [PDF](https://the-vibey-project.github.io/vibey/main/book.pdf),
[EPUB](https://the-vibey-project.github.io/vibey/main/book.epub) or
[print](https://the-vibey-project.github.io/vibey/main/book-print.html).

## Community and license

Questions and critiques are welcome on [Discord](https://discord.gg/Qvu8aYnVS) and in
[Discussions](https://github.com/the-vibey-project/vibey/discussions).

- [Get help](https://github.com/the-vibey-project/vibey/blob/develop/SUPPORT.md)
- [Report a security problem](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)
- [Contribute](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md)
- [Code of Conduct](https://github.com/the-vibey-project/vibey/blob/develop/CODE_OF_CONDUCT.md)
- [Doctrines](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/doctrines.md): the rules the project is run by

[MIT](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE) ©
[Adam Matthew Steinberger](https://github.com/adammatthewsteinberger). The emblem is the krypton atom.

## Say it in one line

vibey is a free, open-source AI principal software engineer for your Claude Code or Codex session: it
asks first, builds in isolation, checks its work and leaves the last word to you.

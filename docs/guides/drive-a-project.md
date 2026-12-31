---
description: Start a vibey project, answer its questions, give it files, pause, resume and unwind it, from a terminal, a chat LLM or Zed.
---

# Drive a project from anywhere

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Every vibey surface does the same four things to a project:
> **start** it, **answer** its questions, **pause and resume** it, and **unwind** it. They all
> run the same audited `vibey` commands, so a project started in chat looks exactly like one
> started in a terminal. Pick the surface you already use; the terminal path below takes about
> five minutes once vibey is [installed](install.md). A device or an LLM can start a project only
> after you set `[hub] projects_root`.

This page is for anyone with vibey installed who wants to run a project, from whichever window
they happen to be in. To let Claude Code or another chat assistant do the driving, see
[Use vibey from another tool](drive-from-an-llm.md).

**Checked** against the vibey source (2026-11-24): the command help of
`vibey new`, `answer`, `gates`, `recover`, `retry`, `abandon`, `inputs`, `projects` and
`hub pair`, the hub's lifecycle code, and the MCP and ACP front doors. The steps
were not run end to end on a fresh machine here.

## How it works

The terminal, a chat assistant and an editor are three ways in to the same project. Each turns
your click or sentence into the same few actions: `vibey new` to start, `vibey answer` to reply,
`vibey recover` to pause, `vibey retry` to resume and `vibey abandon` to unwind. The project's
ledger records each one and who asked.

Starting is the one action that differs. A new project needs a folder, and a device or an LLM
never names one: you say once which folder projects may be made in (`[hub] projects_root`). It
also needs the `run` scope, the hub's permission to start or pause work.

Unwinding cancels the work, not the files. What was written stays on your disk.

## Do it

The terminal path, from nothing to a project you have paused and resumed. Each command needs
`VIBEY_PG_URL` exported.

1. **Make a folder that is a git repository** for the project.

   ```bash
   mkdir -p ~/src/greeter && cd ~/src/greeter
   git init -b main && git commit --allow-empty -m "chore: start greeter"
   ```

2. **Start the project.**

   ```bash
   vibey new greeter --intake "A command-line program that prints hello and the user's name."
   ```

   You should see `project` followed by the project's id, then a line saying what was queued.
   `vibey projects` lists it, newest first, with its phase and open questions.

3. **Start its worker.**

   ```bash
   vibey retry PROJECT_ID --keep-workers --start-worker
   ```

   Replace `PROJECT_ID` with the id from step 2. This is exactly what the hub runs when an
   LLM starts a project: it starts `vibey worker --project PROJECT_ID` in the background.
   (To watch the worker in this terminal instead, run `vibey worker --project PROJECT_ID`.)

4. **Answer its questions.** vibey interviews you before it designs anything.

   ```bash
   vibey gates
   ```

   You should see each open gate, oldest first, with the `vibey answer` command that answers it.
   To accept every suggested answer of the interview:

   ```bash
   vibey answer GATE_ID --defaults
   ```

5. **Pause it.** This stops that project's worker and nothing else; its jobs wait in the queue.

   ```bash
   vibey recover --project PROJECT_ID --stop-workers
   ```

6. **Resume it.**

   ```bash
   vibey retry PROJECT_ID --keep-workers --start-worker
   ```

7. **Watch it** (optional): `vibey status PROJECT_ID` once, or `vibey watch PROJECT_ID` live.

## Skip the interview

When you already know what you want, start the project straight in BUILD. There is no
interview, no research and no planning call, so the first paid step is writing code.

```bash
vibey new greeter --intake "A command-line program that prints hello and the user's name." --build
```

| You have | Add to `vibey new NAME` | What is built |
|---|---|---|
| A short task | `--intake "..." --build` | One work item |
| A Markdown spec | `--intake-file spec.md --build` | One work item (at most 12,000 characters) |
| Your own work plan | `--plan plan.json` | Your items, in your order |

Every item is proved by a command. Give your own with `--check "pytest tests/cli"`, or vibey
takes the project's test command, one it finds in the repository, or has the work write
`scripts/vibey-check.sh`. The command is printed when the project is made; read it before you
start the worker, because a check you did not choose is the weaker proof. A plan looks like
this:

```json
{
  "items": [
    {"item_id": "flag", "title": "Add a --json flag", "verification": {"commands": ["make test"]}},
    {"item_id": "docs", "title": "Document it", "depends_on": ["flag"],
     "verification": {"commands": ["grep -q -- --json README.md"]}}
  ]
}
```

List each item after the ones it depends on; the first depends on nothing.

Nothing asks you a question before the money is spent, so set a cap with
`--max-cycle-dollars` if you want one.

Already answering questions? Stop there and build what you have said so far:

```bash
vibey design skip PROJECT_ID --dry-run
```

Run it again without `--dry-run` to start BUILD. Your intake and the answers you gave become the
task; unanswered questions are withdrawn.

## The details

### The same four actions on every surface

| | Terminal | Chat LLM over MCP | Zed (ACP) |
|---|---|---|---|
| **Start** | `vibey new NAME`, then `vibey retry ID --keep-workers --start-worker` | Ask; it calls `vibey_start_project` | `/new NAME WHAT TO BUILD` in the agent panel |
| **Build without planning** | `vibey new NAME --intake "..." --build`, or `vibey design skip ID` | Ask it to skip the design; `vibey_start_project` with `build`, or `vibey_skip_design` | `/build NAME WHAT TO BUILD`, or `/build` for a project in DESIGN |
| **Never ask about deploying** | `vibey new NAME --no-deploy` | Ask it not to deploy; `vibey_start_project` with `no_deploy` | `/build NAME --no-deploy WHAT TO BUILD` |
| **Answer a question** | `vibey gates`, then `vibey answer GATE_ID ...` | Ask; `vibey_gates`, then `vibey_answer_gate` | A permission request: pick an option |
| **Pause / resume** | `vibey recover --project ID --stop-workers` / `vibey retry ID --keep-workers --start-worker` | Ask; `vibey_pause_work` / `vibey_start_work` | `/pause`, `/start` |
| **Unwind** | `vibey abandon ID --reason "..." --dry-run`, then without `--dry-run` | Ask; `vibey_abandon_project`, dry run first | `/abandon [ID] REASON`, then again with `--confirm` |

The surface-specific guides: [Use vibey from another tool](drive-from-an-llm.md) for Claude Code,
Codex, Cursor, VS Code's own chat, Claude Desktop and Gemini CLI;
and [Drive vibey from Zed (ACP)](acp.md).

### Code you already have

These are terminal commands, because one of them opts into deployment.

| You want | Run |
|---|---|
| Have vibey review it, then finish or change it | `vibey new NAME --review --intake "what it is for"` |
| Deploy it | `vibey new NAME --deploy` |
| Deploy a project that finished without deploying | `vibey deploy start PROJECT_ID` |

Then run `vibey worker --project PROJECT_ID`. At REVIEW, accept to finish, or ask for changes and
vibey designs and builds them. Deployment interviews you and waits for your consent before it
changes anything, and today it ships a stock image rather than your code.

### Before a device or an LLM can start a project

A device never names a folder on your computer. You say, once, which folder projects may be made
in, and each project gets its own subfolder there, made a git repository with one empty commit.
In your own `vibey.toml` (macOS `~/Library/Application Support/vibey/vibey.toml`, Linux
`~/.config/vibey/vibey.toml`), which `vibey hub start` reads:

```toml
[hub]
projects_root = "~/vibey-projects"
```

Restart the hub afterwards (`vibey hub stop && vibey hub start`): it reads the file when it
starts. A `vibey serve` you run by hand reads the `vibey.toml` of the folder you run it in
instead.

With none set, a device can still answer, pause, resume and unwind projects, but **Start a
project** is refused with a message that names this setting. A device also needs the `run`
scope. A pairing grants nothing by default, so name the scopes when you pair it:
`vibey hub pair --scope view --scope answer --scope run` ([hub API](../reference/hub-api.md),
[ADR-0091](../architecture/decisions/0091-devices-may-start-pause-and-unwind-projects.md)).
A device on another computer also needs `[hub] lan = true` and a hub started with
`vibey serve --host <your address>`. An LLM over MCP
or ACP holds `run` by default.

### Starting, and talking to it

Give the project a name and, if you like, say what to build in a sentence or two
(`--intake`). The name is a label: vibey does not require it to be unique, and the project is
known by its id and its folder. From a device or an LLM the name becomes the folder's name, so it
must be up to 64 letters, digits, dots, dashes and underscores, starting with a letter or a
digit, and a folder with that name must not already exist.

vibey then interviews you: it asks what it needs to know before it designs anything. In the apps
the question appears under **Gates**, with a button to accept the suggested answers if you would
rather not think about it. In a terminal, `vibey answer GATE_ID --defaults` does the same, and
`vibey answer --help` lists the other shapes: `QUESTION_ID=ANSWER` pairs, `--choice`,
`--verdict` and `--raw`.

**Give it material to work from.** `vibey inputs add` gives every BUILD run of a project one
pasted text or one file, and `vibey inputs list` shows them by digest, kind, size and name,
never content ([ADR-0104](../architecture/decisions/0104-run-inputs-hash-addressed.md)):

```bash
vibey inputs add PROJECT_ID --file ~/notes/requirements.md
vibey inputs add PROJECT_ID --paste "Use British spelling in every message."
vibey inputs list PROJECT_ID
```

`--paste-stdin` reads the text from standard input instead.

**See what it is doing.** `vibey projects` lists every project with its id, phase, cycle and open
gates. `vibey status PROJECT_ID` shows its phase, queue and engine health; `vibey watch` follows
it live. `vibey loops` shows which loop and which engines a project can run on, at each effort.

### Pausing, resuming and trying again

**Pause** stops *that project's* worker and nothing else: its jobs go back to the queue and
nothing is lost. A worker started with `--all-projects`, which serves every project, is left
running and named; add `--include-shared` to stop it too. `--dry-run` lists what would be
stopped and changes nothing.

**Resume** is `vibey retry PROJECT_ID --keep-workers --start-worker`: it starts the project's
worker again. `vibey retry` also grants more attempts (default 10) to any job that ran out
(an `attempts_exhausted` gate); any other open gate is a decision, so it is only named. Without
`--keep-workers` it first stops the project's old workers, which is the way to unstick a project
that looks frozen. `vibey doctor` says what else is wrong.

### Unwinding

**Unwind** ends a project for good. Before it does anything, vibey shows what it would cancel
(how many jobs, how many waiting questions), and every surface asks you to confirm. It then
cancels those jobs, withdraws those questions and records your reason on the project's ledger.
**The files already written stay where they are**; unwinding changes what vibey does, not what
is on your disk. A project already abandoned is left as it is; a finished project is refused.

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `checkout PATH is held by live project ID (phase ...); two live projects never share a checkout` | One folder holds one live project; a finished (`done`) one lets it go. Devices make a new folder each time, so you meet this from a terminal. | Unwind the old project with `vibey abandon`, or start in another folder. |
| "this host has not allowed projects to be started from a device: set [hub] projects_root ..." | No `projects_root` in your own `vibey.toml`, or the hub started before you added it. | Set it as above and restart the hub. |
| "a folder named NAME already exists on the host; choose another name" | `projects_root` already has that folder. | Pick another name. |
| "No hub answers." | No hub is running on the computer that hosts vibey. | `vibey hub start` (it does nothing if one already runs). |
| `vibey new` exits 75 | The Sabbath: from sundown Friday to sundown Saturday, vibey starts no new work by default. | Wait, or add `--ignore-sabbath` to that one command ([The Sabbath](sabbath.md)). |
| The project sits in one phase | No worker is running, the model is not pulled, or a gate is waiting. | `vibey gates`; `vibey retry PROJECT_ID --keep-workers --start-worker`; `vibey doctor`. |
| `vibey answer` exits 3 | The gate was already answered; the first answer stands. | `vibey gates` shows what is still open. |
| `vibey worker` logs `no recorded conformance for ...` | `vibey doctor --conformance --record` has never passed for that engine on this project, and BUILD never selects an unrecorded engine. | Run it for that engine before starting the worker. |
| Jobs sit `leased` after a worker crash | The lease has not expired yet, or nothing has reclaimed it. | `vibey recover --project PROJECT_ID` (or `--all`) sets them back to `ready`; `vibey retry PROJECT_ID` also stops old workers and starts a new one. |
| A budget cap trips mid-cycle | The project's `max_cycle_dollars` or `max_cycle_turns` cap was reached, by design, and a `budget_exhausted` gate is parked. | `vibey answer GATE_ID --raw '{"max_dollars": 25}'` (or `{"max_turns": N}`) grants more; or leave it parked. |
| An error with a code such as `E0040` | A domain rule blocked the command. | `vibey explain E0040` prints the cause and what to do ([error codes](../reference/errors.md)). |

## Where next

- [Use vibey from another tool](drive-from-an-llm.md): hand the driving to Claude Code, Codex or
  another chat assistant.
- [CLI reference](../reference/cli.md): every flag of `vibey new`, `answer`, `retry`, `recover`
  and `abandon`.

## Say it in one line

Start, answer, pause and unwind a vibey project from any window: every surface runs the same
audited commands, and only starting from a device needs `[hub] projects_root`.

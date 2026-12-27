# 0134 — Lane storms become a family command that submits every attempt through a loop's queue

**Status:** proposed, awaiting the operator's merge · **Date:** 2026-12-26 ·
**Cites:** sub-doctrines 7.c, 8.a, 8.b, 8.c, 8.g, 8.j, 9.b, 9.c, 10.e, 10.f, 10.h, 12.c, 12.d, 12.j;
SD-01 · **Related:** ADR-0002, ADR-0046, ADR-0054, ADR-0057, ADR-0064, ADR-0107, ADR-0115 ·
**Issue:** [#716](https://github.com/the-vibey-project/vibey/issues/716) · **Evidence:** `develop` at
`5eff86ef2`, read 2026-12-26. Every `file:line` is at that commit unless it names an open pull request.

**Owes:** the operator's answer under *Question left to the ratifier*, and the child lanes under
*Lanes*. Nothing here is built by this record.

## Context

The storm that built 3.0.0 is a set of scripts beside the plan it ran, not a command of the family.
`STORM` below is `docs/plans/qwenstorm-3.0.0`.

- The lane driver puts an integration clone's source on `sys.path` (`STORM/tools/qwenlane.py:26`) and
  runs the model in its own child process (`run_attempt`), so it does not share the loop's one
  instance with workers and the command line, as 8.c requires
  (`docs/governance/doctrines.md:270`).
- The repository, label and pace are literals: `STORM/tools/file-suite.py:29-30`,
  `STORM/tools/file-issue.py:34-38`.
- The queue and the settled sets are plain files (`STORM/queue.txt`, `integrated.txt`,
  `abandoned.txt`; `STORM/tools/storm-queue.sh:11-17`, `:37`), and unattended mode is the existence
  of a marker file (`storm-queue.sh:18`).
- The in-tree storm, `run --storm` (`src/vibey/cli/qwenloop/controllers/qwenloop_app.py:634`), sweeps
  one shared checkout under `--repos-root`, has no dependency queue and no isolation, and its owner
  default is a person (`:82-86`).

Since the issue was written, three of its child lanes have landed: every storm plan carries the
editing rules (`src/vibey/application/qwenloop/services/storm.py:73`, `:123`), a checked guard
restores gutted files with its thresholds as keys (`domain/qwenloop/models/qwen_config.py:37-40`),
and the in-tree storm never counts a gutted attempt as complete (`qwenloop_app.py:726-734`).
`vibey loop submit` (PR #2623) and the loop client it uses (PR #2597 and the loop-service lanes) are
open, not merged.

## Decision

### 1. Home: `vibey storm`, in the `engine` context

`vibey storm submit|status|abandon` and the worker that runs a lane live in the `engine` context.
It is the only home that can reach both things a storm needs: the context edges
(`pyproject.toml`, `[tool.vibey.layout.context_imports]`) let `engine` import `gh`, `runners` and
`bootstrap`, while `gh` and `qwenloop` import only `runners`. So `vibey-gh storm` cannot submit to a
loop, and `run --storm` on the runner can reach neither the forge adapters nor the queue. One package
(ADR-0115) has removed the old question of Python floors.

`run --storm` on `gptossloop` and `qwenloop` stays until `vibey storm` has run a real backlog, then
is removed with a deprecation entry.

### 2. A lane is a job; a storm is a project

A storm is a vibey project and each lane is a job of kind `storm_lane` in the PostgreSQL queue
(ADR-0002). Dependencies are job dependencies, and the existing machinery supplies what the scripts
hand-built: a lease that expires when a worker dies, dependency release, priority (ADR-0054,
replacing `storm-priority.py`), an append-only ledger, and a human gate for a blocked lane.

- A lane is identified by `(storm, slug)`. Submitting the same plan twice enqueues nothing new.
- A lane whose dependency is abandoned parks at a human gate. No worker waits on a person.
- A dependency is settled when its pull request is **published** (its dependants stack on its branch)
  or **merged**, by `[storm] depends_on_settled`, default `published`.

### 3. Every attempt goes through the loop's queue

An attempt is one pinned run sent with the same loop client `vibey loop submit` uses, in process,
never by shelling out. The storm owns the plan text, the repair prompt, the attempt count, the lane's
wall clock and the verdict. The loop owns the model, the seat, the run's deadline and its events.

- The run id is derived from `(storm, slug, attempt)`, so a replayed job re-attaches to its own run
  and never starts a second one.
- Saturation (exit 75 in PR #2623) defers the job and spends no attempt. Unroutable (69) parks it.
- Storms run on the **paid loop** by default (`[storm] loop = "paid"`, engine `claudeloop`), the
  same default the engine surface has (ADR-0107): the operator's ruling of 2026-12-26. The
  sovereign loop is a declaration.
- A capacity rejection outranks a completion claim. When the paid engine cannot carry an attempt,
  the lane moves only to the declared failover (`[failover] target_engine`); with none, it parks.

### 4. Declared state

The plan is a reviewed file in the repository, `docs/plans/<storm>/storm.toml`: the lanes (slug,
issue, dependencies) and nothing that changes as the storm runs. Settings are a `[storm]` table in
`vibey.toml`. Everything that changes (claimed, published, merged, abandoned, blocked) is job state
and ledger events, so no `integrated.txt` is written and nothing is lost with a machine (10.h). A
stranger with a clone and a database restore can resume; a stranger with only the clone can submit
the same plan again, and lanes whose issue already has a merged pull request settle without a run.

Unattended running is not a second switch. It is `[autonomy] standing_grant` in `.vibey-gh.toml`,
with that table's `never` list (12.d).

### 5. Isolation

Each lane gets its own clone under the storm home (`VIBEY_STORM_HOME`; a volatile path is refused
with exit 78, ADR-0057) with no remote, no credential helper and `core.hooksPath=.githooks`, as
`STORM/tools/lane-setup.sh:29-31` does today. The gap is closed by running `vibey-gh setup` in the
clone, so the shims have framework hooks to chain to
(`tests/meta/test_githooks_reach_the_framework.py`). A lane refuses to start when its interpreter
resolves outside itself (`STORM/tools/qwenlane.py:188`). Publishing is done by the storm, outside
the lane. Forge text reaches a prompt only as fenced, attributed data (12.j, `storm_trust.py`).
Running lanes as a separate OS user (`STORM/specs/storm-lane-os-user.md`) is a later child: until it
lands, isolation is defence in depth and is reported as that (10.f).

### 6. Completion evidence

A lane is complete only when all of these hold:

1. a change survived: the tree differs from the base, and no file was restored by the gutted-file
   guard (the rule at `STORM/tools/qwenlane.py:292`);
2. the commands under the spec's "Checks" block, run by the storm and not by the model, exit 0;
3. `git diff --check` is clean and the commit passes the hooks.

Anything else is recorded by name (`claimed-complete-without-surviving-changes`, `check-failed`),
feeds the next attempt, and after the last attempt parks the lane. A verdict is never evidence (9.c).

### 7. Specs and issues

The spec is a declared schema: Title, Why, Required behaviour, Where to change, Acceptance criteria,
Tests to write first, Checks, Out of scope. Filing goes through the forge adapter's `create_issue`
(`src/vibey/infrastructure/gh/services/interfaces/forge_adapter_interface.py:272`), so Forgejo,
GitHub and the rest are one path (8.b, 10.e). Each body carries a `<!-- vibey-storm:<storm>/<slug> -->`
marker; filing again edits rather than duplicates. Writes are paced by `[storm] filing_pace_seconds`.

### 8. Review and integration

There is no private integration branch. Each completed lane is pushed as a pull request into the
declared integration branch (`.vibey-gh.toml [branches]`) and lands through the merge train, with its
required checks and approval. Batch review is the operator reviewing pull requests, or the approver
under 12.f when unattended. The storm never merges.

### 9. Measurement (8.g)

Each attempt records queue wait, run latency, turns, outcome and restored files; each storm records
throughput and queue depth. They are ledger events of the storm project, and the loop's own
measurement log (PR #2597) keeps the run-level figures. No second metrics store.

### 10. Configuration (12.c)

| Key (`[storm]` in `vibey.toml`) | Default |
|---|---|
| `repository` | the clone's declared forge repository |
| `labels` | `["vibey-storm"]` |
| `loop` | `"paid"` |
| `engine` | `"claudeloop"` |
| `model` | unset: the engine's own default |
| `attempts` | `3` |
| `lane_timeout_seconds` | `5400` (today's watchdog, `lane_watchdog.py:66-70`) |
| `attempt_timeout_seconds` | `2400` |
| `stall_timeout_seconds` | `1200` |
| `depends_on_settled` | `"published"` |
| `filing_pace_seconds` | `8.0` |

The forge is the one `vibey-gh` already declares. Parallelism is not a storm key: the loop's measured
capacity decides it (8.c, 8.j).

### 11. Names

The command is `vibey storm`, which no runner rename touches. State is job state, so it carries no
runner's name. `engine` takes adapter ids; `loop` takes `sovereign` or `paid`.

## How each non-negotiable still holds

- **No worker blocks on a human:** blocked and exhausted lanes are parked jobs with gate rows.
- **Idempotent under replay:** `(storm, slug)` for the job, `(storm, slug, attempt)` for the run, the
  marker for the issue, the branch name for the pull request.
- **Append-only ledger:** history is events; nothing rewrites a settled lane.
- **Credits are not rate limits:** the loop's capacity states are passed through unchanged.
- **Never implement on `main`:** lanes publish pull requests only.

## Consequences

**Good.** One queue, ledger and model instance serve workers, the command line and storms. The
hand-built queue, priority log, checkpoint and durability tools have replacements in the family. A
second repository can run a storm without editing a script.

**Bad.** A storm now needs PostgreSQL and the bus, where the scripts needed a shell. The command
waits on the loop-service and `loop submit` work. Publishing when the dependency is published, not
merged, means a rejected parent invalidates its stacked children.

## Alternatives rejected

- **`vibey-gh storm`:** `gh` cannot import `engine`, so it could not reach the loop queue without
  widening the context edges for one command.
- **A `storm` verb on the sovereign runner:** the runner cannot import `gh`, and a runner that
  schedules its own instance inverts 8.c.
- **Keeping the scripts:** 10.e calls delivery tooling a project ships and does not run untested.
- **A private integration branch:** a second merge path beside the merge train, with weaker checks.

## Question left to the ratifier

**Open:** should a dependency count as settled when its pull request is **published** (faster; a
rejected parent invalidates its stacked children) or **merged** (no wasted stacked work)? The draft
proposes `published` and keeps it a key; the operator has not ruled on it.

## Verification owed at implementation

- A replayed `storm_lane` job re-attaches to its run and starts no second one.
- An attempt that claims completion with no surviving change parks after the last attempt.
- A lane clone runs the framework hooks, has no remote and refuses a foreign interpreter.
- A second `storm submit` and a second filing change nothing.
- One real storm of at least two dependent lanes on the operator's hardware, with its measurements.

## Lanes

| Slug | Files | Depends on | Before ratification? |
|---|---|---|---|
| `storm-plan-schema` | `domain/engine/` plan and spec models and parser | none | no |
| `storm-config` | `domain/engine/` `[storm]` settings, `docs/reference/configuration.md` | none | no |
| `storm-lane-workspace` | `infrastructure/engine/` isolated clone with hooks | `storm-config` | no |
| `storm-completion-rule` | `application/engine/` the evidence rule of §6 | `storm-plan-schema` | yes, as a pure class |
| `storm-lane-handler` | `application/engine/` the `storm_lane` job handler | the four above, `loop submit` (#2623) | no |
| `storm-filing` | `application/engine/` spec to issue through the forge adapter | `storm-plan-schema` | no |
| `storm-publish` | `application/engine/` branch and stacked pull request | `storm-lane-handler` | no |
| `storm-cli` | `cli/engine/` `vibey storm`, `docs/reference/cli.md` | `storm-lane-handler`, `storm-filing` | no |
| `storm-measurement` | ledger events for §9 | `storm-lane-handler` | no |
| `storm-lane-os-user` | `infrastructure/engine/` | `storm-lane-workspace` | no |
| `storm-retire-scripts` | `STORM/tools/`, `run --storm` | one real storm run | no |

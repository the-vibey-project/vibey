# Fleet program: dogfooding mechanics

> **Status as of 2026-09-15: dormant.** These scripts drove the August 2026 dogfooding runs
> (ADR-0017). They are kept as a record. Re-point them at the monorepo before reusing them.
>
> Every plan file in this directory has landed, except `b-soft-stop-agyloop.md` (agyloop still has no
> `wind-down`) and two `d0-*` items whose landing is unverified. See
> [Plan-file status](#plan-file-status).

This directory holds the per-run plan files that drive the fleet program autonomously, one *loop runner
at a time, in disposable worktrees. The overall program plan (sequencing, verified state, phase
breakdown) is [`docs/plans/fleet-program-runbook.md`](../fleet-program-runbook.md).

## Why the scripts no longer run

The scripts assume separate checkouts at `~/git/<runner>`, with GitHub remotes under
`adammatthewsteinberger/<runner>`. Those GitHub repositories no longer exist. The runners live in this
repository under `src/vibey_runners/` (ADR-0021), and the only remote is `the-vibey-project/vibey`.

As written, they fail like this:

- `run.sh`, `land.sh` and `status.sh` fail at `git fetch` or `gh pr` for any runner repository.
- `smoke.sh --live` passes a `--max-dollars` option that pytest does not define.

## Launching a run

```bash
scripts/fleet/run.sh REPO PHASE [DRIVER]
```

For example:

```bash
scripts/fleet/run.sh agyloop b-soft-stop agyloop
scripts/fleet/run.sh vibey e1-live-engines claudeloop
```

The script does three things:

1. It creates (or reuses) `~/.cache/fleet-worktrees/<repo>-<phase>` on branch `chore/<phase>`, off
   `origin/develop`.
2. It hands the plan file `docs/plans/fleet/<phase>-<repo>.md` to the chosen driver, with the agreed caps
   (`--max-turns 800 --max-dollars 80 --max-wait 21600`).
3. It pins `--cwd` to the worktree on every subcommand that supports it.

`run.sh` injects no system-prompt note. Protected paths are named in each plan file and enforced by
`land.sh`. claudeloop has since gained `--append-system-prompt`, from
`c2-append-system-prompt-claudeloop.md`, but `run.sh` does not use it.

## Landing a run

```bash
scripts/fleet/land.sh REPO PHASE
```

The script pushes the branch, opens (or reuses) a PR against `develop`, and watches checks. It
squash-merges **only if every check is green and the diff does not touch a protected path**. A
protected-path diff or a red PR is left open with an explanation, and is never silently merged.

## Smoke-testing the fleet

```bash
scripts/fleet/smoke.sh \
  [--repo NAME]... [--live] [--skip-conformance]
```

This is the fleet-wide gate. It runs against each repo's actual primary checkout, on its current branch.
It defaults to all 5 repos. Pass `--repo NAME` (repeatable) to scope it.

It is the same 7-gate sweep every PR is judged on:

- 4x 100%-branch coverage layers;
- ruff check/format;
- mypy --strict;
- lint-imports;
- bandit;
- pip-audit.

For vibey, it adds the two-mode `tests/live/` harness (ADR-0030) and `vibey doctor --conformance` across
every installed engine binary.

It is meant to be green before any TestPyPI/PyPI publish (Phase F's `harness` gate).

### The two test markers

The harness has two markers in `pyproject.toml`:

- `live` is faked mode: real loop binaries driven by scripted agents.
- `paid` uses real models. It needs API keys and costs money.

The default `addopts` exclude only `paid`. Real-model tests are selected with `pytest -m paid`.

`smoke.sh --live` still runs `pytest -m live --max-dollars 5` with `VIBEY_LIVE_ENGINES` set. pytest
defines no `--max-dollars` option, so that invocation aborts with an unrecognized-argument error.

## Protected paths

A run must not modify these without explicit human review:

- `tests/infrastructure/db/test_chaos.py`: the chaos test.
- `tests/domain/test_noloss*.py`, `tests/domain/test_briefing.py`: the no-loss property suite.
- `tests/system/test_delivery_stage_set.py`: the full-cycle system test.
- `tests/live/**`: the two-mode harness (`-m live` faked, `-m paid` real), landed with vibey PR #17.

### What enforces the rule now

**`land.sh`'s refusal is superseded** (#213). It was the only guard, it was dormant, and it targeted
repositories that no longer exist. The rule is now enforced from configuration, in the repository
itself:

- **Code owners.** `.github/CODEOWNERS` owns these paths (and itself). `require_code_owner_review = true`
  on both rulesets in `.vibey-gh.toml` makes GitHub demand the owner's approval.
- **The merge train.** `[merge_train] protected_paths` in `.vibey-gh.toml` makes it refuse such a pull
  request outright ("needs a human merge"). It must refuse, because its `--admin` fallback would bypass
  the code-owner review.
- **A test.** `tests/meta/test_protected_paths_agree.py` fails when those two lists drift apart, or when
  a pattern stops matching any tracked file.

The no-loss suite is now measured as well as protected. CI's required
`No-loss property suite (10,000 examples)` job runs it at the definition of done's 10,000 examples per
property.

`land.sh` keeps its old `PROTECTED_PATTERN` only because this page and `run.sh` still describe the
dormant fleet flow. It is not the source of truth. The list above is.

## Known gaps that shape the launcher today

- **codexloop's `run` has no `--cwd`.** This is still true at codexloop 0.4.0. The c-guardrails phase
  added `--cwd` across claudeloop only, not to `codexloop run`. `run.sh` works around it by `cd`-ing into
  the worktree before invoking codexloop. This is exactly the class of incident `--cwd` normally
  prevents, so codexloop runs need extra care.
- **`cursor-agent` is not installed** on the development machine (checked 2026-09-15; `codex` now is).
  Until it is, cursorloop plan files assume a driver of `claudeloop`. That is cross-repo dogfooding:
  claudeloop's own agent does the work on the cursorloop code. When this was written (2026-08-17),
  `codex` was missing too.

To see what is in flight, run `scripts/fleet/status.sh` at any time. It tabulates every worktree under
`~/.cache/fleet-worktrees/` with its PR and check state.

## Plan-file status

Checked against `src/vibey_runners/` and `src/vibey/` on 2026-09-15.

### Landed

**`agent-docs-{agyloop,claudeloop,codexloop,cursorloop,vibey}`**

- Evidence: each runner directory carries `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` and the agent-surface
  trees.

**`b-soft-stop-codexloop` (+ `-fixup`, `-fixup2`), `b-soft-stop-cursorloop`**

- Evidence: `WindDownCommand` in `codexloop/domain/control.py`, `WindDown` in
  `cursorloop/domain/control.py`, the `wind-down` CLI, and exit 75.

**`c-guardrails-claudeloop` (+ `-fixup`), `c2-append-system-prompt-claudeloop`**

- Evidence: `--cwd` across claudeloop's CLI, and `--append-system-prompt` on `claudeloop run`.

**`c2-harness-fix-agyloop` (+ `-fixup`), `c3-harness-handshake-agyloop`**

- Evidence: the CLI-gateway capacity probe, `--no-probe`, and the codesigned harness in `agyloop`.

**`c4-wire-events-sink-codexloop`, `c4-wire-events-sink-cursorloop`**

- Evidence: `JsonlRunEventSink` constructed in each runner's `bootstrap.py`.

**`e1-live-engines-vibey` (+ `-fixup-runid`), `e1-loop-event-map-vibey`,
`e1-loopadapter-conformance-hang-vibey`, `e1-conformance-timeout-vibey`**

- Evidence: `LoopProcessAdapter`, `loop_events.LOOP_EVENT_MAP`, `--run-id` in
  `infrastructure/engines/argv.py`, and `tests/live/`.

### Open

**`b-soft-stop-agyloop`**

- Evidence: agyloop has no `WindDownCommand`, no `wind-down` command (only the unrelated `unwind`), and
  no `write_handoff_marker`.

### Unverified

**`d0-completion-detection-cursorloop`, `d0-meta-status-codexloop`**

- These were not checked against the runner code.

`patches/cursorloop-wind-down-draft.patch` is superseded by the landed cursorloop wind-down.

## Concurrency

At most 5 runs are in flight at once (agreed budget). Each run gets its own worktree and PR. The runs
don't interact, except by landing onto the same `develop` branch. So land in whatever order goes green
first.

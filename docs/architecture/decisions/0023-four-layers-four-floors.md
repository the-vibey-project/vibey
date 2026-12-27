# 0023 — Four layers, four floors: 100% branch coverage per layer, each its own gate

**Status:** accepted · **Date:** 2026-08-15 (recorded 2026-09-15)

## Context

The M0 scaffold gated `domain/` at 100% and the whole package at 90%. A single aggregate number hides where the missing 10% lives: the pure phase machine can be perfect while the queue's crash paths — the code that only runs when a worker dies mid-lease — go untested, and the aggregate still passes. In a system whose design *is* the failure paths (leases expire, workers are killed, engines reject on capacity), an untested branch is by construction one of those paths.

PR #3 (2026-08-15) brought `application/`, `infrastructure/` and `cli/` to 100% branch coverage and, rather than one gate at 100%, made four. PR #70 later unified the test run (one `pytest --cov` under xdist against a template database) and kept the four `coverage report` gates over the single data file.

## Decision

**Every architectural layer — `domain/`, `application/`, `infrastructure/`, `cli/` — carries a 100% *branch* coverage floor, enforced in CI as a separate gate per layer.** One test run produces the data; four `coverage report --include='src/vibey/<layer>/*' --fail-under=100` commands judge it.

- **Branch, not line.** A line is covered when any path through it runs; a branch is covered only when both outcomes run. The untested `else` is where the reaper, the capacity rejection and the replay guard live.
- **Per layer, not aggregate.** A layer that drops below the floor names itself in the failing gate; an aggregate names nothing.
- **Suppressions are part of the bar.** A `# pragma: no cover`, `noqa`, `nosec` or `type: ignore` without a written reason at the site is the bar moving in the dark (runbook 18's suppression census). The preferred answer to "this branch is hard to test" is to test it — PR #76 tested the `kopf.run` delegation and the missing-extra `ImportError` rather than pragma them.
- **`tui/` is outside the floor.** It is the one layer with no gate today. This is recorded here as an exemption rather than an oversight; lifting it is a change to this ADR.

## Consequences

**Good.** "Is the failure path tested?" is answered by the build, per layer, on every push. The floor has held through the worker, the operator, the deployment stage set and the absorption, and repeatedly found real bugs while being reached (PR #3 fixed rotation weights that had never matched ADR-0005; the `BrokenPipeError` branch that closed stderr).

**Bad.** Every new branch costs a test before it can merge, and a mechanical refactor of the tree is expensive precisely because it cannot lower the number (ADR-0016 accepts this cost explicitly). Test-suite time is the pressure valve: PR #70 bought parallelism rather than lowering the floor, and PR #117 moved the suite off the commit hook rather than shrinking it.

**Rule status.** Binds every future change, survives any rewrite, and is about how this project treats its own work: it passes ADR-0020's test and is filed as sub-doctrine 9.h (the floor is never lowered), which the operator's merge of the change that adds it ratifies.

## Alternatives rejected

- **One aggregate floor at 90% or 95%.** The M0 state. Hides which layer is short and lets the crash paths be the missing fraction.
- **Line coverage at 100%.** Cheaper to reach and misses exactly the `else` branches this system is made of.
- **A ratchet (never lower than last run).** Allows a permanently sub-100% layer as long as it does not get worse; the failure paths stay untested forever.
- **Per-file floors.** Finer than a layer but noisier; the layer is the unit the onion contract already draws, so the gates and the import-linter contracts speak the same vocabulary.

## Amendment, 2026-12-19: where the floors are enforced

**The floor does not move; where it is checked does.** The four 100% branch floors stay at 100% and are still enforced in CI, but no longer by every pre-push and every pull-request run. The plan is [docs/plans/test-tiers.md](../../plans/test-tiers.md): the earlier a step runs, the less it tests, and the floor is held while the code is written, not only by the pipeline that moves it. Evidence for the cost it removes: one full run on a 10-core machine measured 19,782 tests at 208 s wall and 651 s CPU, and the pre-push hook and the pull-request `gates` job repeated that same work.

- **T0, `git commit`:** ruff and the commit-message check. Nothing else.
- **T1, `git push`:** `vibey-gh cover-changed --run-selection`, `lint-imports`, and `mypy --strict` where Python changed (`scripts/prepush_tier.py`). The tests the change can affect run with branch coverage, and every added or changed line or branch that nothing covers fails the push. The whole-layer floors, bandit and pip-audit are no longer in the push; `VIBEY_PREPUSH_FULL=1` runs them locally, as the hook used to on every push.
- **T2, a pull request into `develop`:** the `gates` job runs the selected tests and the same diff-coverage gate instead of the whole suite and the four reports, **when the affected-tests selection can narrow the change**. Any doubt (no map, a stale map, a changed `pyproject.toml`, workflow, `conftest.py`, migration or lock file, a file the map has never seen) selects the full suite, so a doubt is never a skip. The job's name and the other required check names are unchanged, `gates` always runs and always reports, and bandit and pip-audit still run in it.
- **T3, everything else:** a push to `develop` or `main`, the merge queue, a pull request into `main`, the nightly and a dispatch run the full suite and the four 100% floors, unchanged. The full run on `develop` also records which test executed each line and caches the affected-tests map the next pull request reads. A line that lost its only test through a deletion elsewhere is caught here, before a release.
- **At authoring time:** the same command runs after each edit of a file under `src/vibey/` (a Claude Code `PostToolUse` hook, `scripts/cover_hook.py`; Cursor, Codex and Antigravity run the command by hand, as a step).

The "Bad" consequence above ("every new branch costs a test before it can merge") is unchanged and still enforced; what changes is when the author learns of it. The `--maxprocesses=8` cap in the default `addopts` is replaced by one worker per core bounded by the database server's free connections, its `max_connections` less what other sessions already hold (`tests/conftest.py`). This amends the enforcement text of this ADR only; it adds no ADR, and the floor's rule status (sub-doctrine 9.h) is as before.

## Amendment, 2026-12-21: the levels are a declared ladder

[ADR-0120](0120-the-gates-are-a-declared-ladder.md) declares the steps that check the floors, and the steps before them, in `[gates]` in `.vibey-gh.toml`, and splits the run over shards whose coverage is combined before the floors judge it. The floors are unchanged.

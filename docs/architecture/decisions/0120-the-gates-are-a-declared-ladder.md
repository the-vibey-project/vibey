# 0120 — The gates are a declared ladder, run in parallel

**Status:** accepted · **Date:** 2026-12-21

**Canon:** sub-doctrine 9.m — *the gates are a ladder* (new). It is law from the operator's ratifying merge of the change that carries it (ADR-0020).

## Context

The gates grew as separate lists: the pre-commit and pre-push hooks, a pull-request tier inside `ci.yml` (ADR-0023, amended 2026-12-19), and the full tier. Nothing said that a later stage held what an earlier one checked, and a pull request into a feature branch ran no CI at all. The suite ran as one step in one job; on 2026-12-21 that step took 1175 s and the run of `develop`'s tip was cancelled at the job's 20-minute limit (run 50896897690).

## Decision

**One table declares the ladder.** `[gates]` in `.vibey-gh.toml` names five levels, what each ADDS, the checks each check is, and which trigger earns which level. A level is its additions plus every level below it, so it holds the level below by construction.

| Level | Earned by | Adds |
|---|---|---|
| `commit` | the pre-commit and commit-msg hooks | ruff check and format, secret scan, commit message |
| `push` | the pre-push hook | import contract, `mypy --strict`, the affected tests with changed-line coverage, provenance |
| `feature` | a pull request into any other branch | lock check, workflow audit, npm advisories, TypeScript artifacts, corpus index, marketplace |
| `integration` | a pull request into `[branches] integration` | bandit, pip-audit, skip markers, no-loss, PostgreSQL and Python compatibility, docs, images, chart, cluster smoke |
| `release` | a pull request into `[branches] release` (promotion and patch alike), a push to either permanent branch, the nightly, the merge queue, a dispatch | the whole suite, the eight 100% branch floors, diff coverage of that run |

**One exception to the ladder, on one pull request.** The promotion of `develop` to `main` runs the whole suite and the floors but not diff coverage: its diff is develop's history, and each of those lines is judged on its own pull request into `develop`. A patch pull request into `main` is judged. No full-tier run held diff coverage before the ladder, and measured on 2026-12-21 the diff to `main` held uncovered `tui/` lines, which no floor covers.

**Three readers, no second list.** `scripts/prepush_tier.py` runs a level locally; the CI `plan` job asks `vibey-gh gates level` which level the run earns; `vibey-gh gates list` shows a person. `tests/meta/test_gate_ladder.py` fails when a level loses a check, when a trigger moves, when a reference names no real job or step, or when `ci.yml`'s `if:`s run a level's check below or skip it at its level.

**A doubt runs more.** An unknown event or base earns `release`. A plan that fails leaves `level=release`, `narrow=false` and every shard. Below `release`, a change the affected-tests selection cannot narrow runs the whole suite and the floors.

**Parallel at every level.**

- The pre-push hook runs its static checks beside the tests and reports every failure of a wave.
- CI splits the suite over `[gates] test_shards` runners (`VIBEY_SHARD`, whole files, weighted by test count). `gates` stays the required check: it combines the shards' coverage and holds the floors, and its first step fails when a shard was lost.
- Each Python compatibility interpreter is split over `compatibility_shards` runners.
- arm64 builds on an arm64 runner beside amd64, not after it under emulation.

**A lighter run cannot satisfy a protected branch.** Check runs belong to the commit, not the pull request, so a `feature` run publishes `gates (feature)` and `CI result (feature)`. A ruleset on `develop` or `main` finds its required names missing and blocks, after a retarget or for a second pull request on the same head alike.

**A moved base reruns CI.** Retargeting a pull request starts no `pull_request` run, so `retarget.yml` dispatches CI for the head branch.

## Consequences

- A pull request into a feature branch now runs CI.
- The suite's step is in the jobs `Test shard i/n`, which are not required checks by name; `gates` and `CI result` are, and both fail when a shard does. A red-branch issue reproduces a lost shard with the whole suite, not one test.
- More runners per run: each shard pays its own setup.
- A fork's retargeted pull request is not rerun until its next push; its required checks are missing until then, which blocks the merge. So is `No skip markers`, which only a `pull_request` run produces.
- A pull request moved from `develop` to `main` still shows the integration-level checks until the dispatched run reports. That was so before the ladder, with no rerun at all. Likewise a second pull request into `main` on the same head can see them before its own run reports.
- Open: `integration` and `release` publish the same names. Separating them renames required checks in both rulesets, which is its own change with its own rollout.
- `[gates]` is this repository's table. The managed workflow templates adopters install do not read it yet.
- The pre-commit framework runs its hooks one after another; they take about a second, so no runner of our own replaces it.

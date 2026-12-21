# Test tiers: how much testing each step of the pipeline asks for

**Superseded in its levels by [ADR-0120](../architecture/decisions/0120-the-gates-are-a-declared-ladder.md)**
(2026-12-21): the ladder has five levels declared in `[gates]`, and the CI shards it proposed are built. What follows is
the plan as written.

**Status:** proposed plan, 2026-12-19. Not ratified; it amends the way ADR-0023 is enforced (the 100% floor stays; where
it is checked moves), so the operator's merge is the decision. **Evidence:** `develop` @ `b3aec1f8a`, one full run on a
10-core Mac (`pytest -n auto --no-cov`): 19,782 tests, 208 s wall, 651 s CPU. The measurement is one machine under
load from other sessions; treat the shape as firm and the seconds as approximate.

## The ask

The operator's instruction: the earlier a step runs, the less it should test. Pre-commit is tiny, pre-push a little
more, feature to `develop` more, `develop` to `main` the full amount. The 100% branch-coverage rule must be enforced
**while the code is written**, as an operations requirement, instead of as a burden on the pipeline that moves code.
And the tests should run in parallel as far as they can.

## What runs today

| Step | Runs today | Cost |
|---|---|---|
| pre-commit | ruff (fix, format), Conventional Commit check | seconds |
| pre-push | mypy `--strict`, the other static gates, import-linter, the **whole suite with branch coverage**, the four 100% layer gates, bandit, pip-audit | about 3.5 min on a quiet 10-core machine, 13 min measured under contention |
| pull request into `develop` | `ci-areas` narrows the jobs by diff; the `gates` job still runs the whole suite and the four floors on any Python change | one full suite per push |
| `develop` to `main`, nightly | everything on the full matrix | already the full tier |

The pre-push step and the pull-request `gates` job do the same work. Coverage instrumentation is not the cost: the
suite costs the same with and without it (the existing note in `.pre-commit-config.yaml` measured 147 s both ways).

## Where the time goes

Volume is not the problem. The wall time is the slowest stragglers, because `-n auto` waits for the last worker:

- one test takes 124 s and two more take 124 s; five take 64 to 70 s; about 20 more take 10 to 40 s;
- the 124 s and 68 s ones are `vibey doctor` tests that run the real command, which blocks about 40 s waiting on a real
  child process (profiled: `kqueue select` inside asyncio's child watcher, called from `cli/main.py::doctor`);
- `tests/application/test_conformance.py` has nine tests at about 10 s each, which wait on real sleeps;
- the remaining top-40 are real binaries, a real database setup and two end-to-end stories.

Cutting those stragglers is worth more than any test selection scheme, and it helps every tier. It is the first piece of
work and is in progress as its own pull request.

## The proposed tiers

| Tier | When | Runs | Target |
|---|---|---|---|
| **T0** | `git commit` | ruff on the staged files, the commit-message check. Nothing else. | under 5 s |
| **T1** | `git push` | the tests **affected by the changed files**, with branch coverage on the changed lines; `lint-imports`; `mypy --strict` on the changed trees only (mypy's cache makes this a few seconds). No bandit, no pip-audit, no whole-layer floors. | under 60 s |
| **T2** | pull request into `develop` | everything T1 does, widened by `ci-areas` to the affected areas, plus a **diff-coverage gate**: every added or changed line and branch is covered. The required check names stay (`gates` and the rest), so the rulesets stay valid. | a few minutes, sharded |
| **T3** | pull request into `main`, push to `main`, nightly, dispatch | the full suite, the four 100% layer floors, bandit, pip-audit, the 10,000-example no-loss run, the full matrices | unchanged; this is the backstop |

### How "affected" is decided, and why it fails safe

A test is affected when a changed source file is one that test executes. The map comes from the coverage database
itself (`coverage` records which test touched which file when dynamic contexts are on), rebuilt on every T3 run and
cached. Three rules keep a wrong map from passing a bad change:

1. **Doubt runs the full tier.** A changed file the map has never seen, a stale map, or a changed test helper,
   `conftest.py`, `pyproject.toml`, a migration or a lock file runs everything. This is the same stance as
   `.github/ci-areas.toml`: a skipped check passes on GitHub, so a doubt is never a skip.
2. **`tests/meta` and the architecture guards always run.** They are fast (about 30 s for 6,800 tests) and they are the
   guards against drift, so they are in every tier.
3. **T3 is complete.** Whatever T1 and T2 skip, `develop` to `main` and the nightly run, so a miss is caught before a
   release and named, never silent.

### 100% coverage "as it programs"

The floor moves from a push-time gate to an authoring-time one, and stays a gate at T3:

- a command, `vibey-gh cover-changed`, runs the affected tests for the files you changed with branch coverage on and
  prints the **uncovered lines and branches in those files**, exit status non-zero when there are any;
- an agent hook runs it after each edit of a file under `src/` (Claude Code `PostToolUse`), so the code is written
  with its tests and the gap is shown the moment it opens. Cursor, Codex and Antigravity get the same command as a
  documented step, because only Claude Code has this hook (the four agent trees must stay in parity);
- T1 and T2 run the same command, so a change that skipped the hook still cannot reach `develop` with an uncovered
  line;
- T3 keeps the four whole-layer 100% floors, so a line that lost its only test through a deletion elsewhere is still
  caught.

## Parallelism

Already on: `-n auto --maxprocesses=8 --dist=loadgroup`, a per-worktree template database. Proposed:

1. **Lift the cap.** `--maxprocesses=8` leaves cores idle on a larger machine. Use the core count, bounded by the
   database's connection limit (the per-worker database is cloned from the template).
2. **Shard the `gates` job in CI** across several runners (`pytest --splits`-style by recorded duration), with the
   coverage data combined by one final job that applies the floors. Required check names are kept by keeping the
   aggregate job's name.
3. **Balance by measured duration, not by count.** Record per-test durations at T3 and let the scheduler place the
   slowest first; the straggler tail is the whole wall time today.
4. **Keep the slow, honest tests, but out of the early tiers.** A test that runs a real engine binary or a real
   database setup stays (it proves something a fake cannot), is marked, and runs at T3.

## Order of work

1. Cut the stragglers (in progress, own pull request; no behaviour change, no weaker assertion, no new exception-list
   entry).
2. Add `vibey-gh cover-changed` and the affected-tests map, with tests, behind the fail-safe rules above.
3. Switch the pre-push hook to T1 and the pull-request `gates` job to T2; keep T3 as is.
4. Shard `gates` and lift the process cap.
5. Add the authoring hook and document it for the other three agent trees.

Steps 2 and 3 change what the required `gates` check proves on a pull request and amend the enforcement text in
ADR-0023 and the generated front doors, so they need the operator's decision before they merge.

## Risks and what answers each

| Risk | Answer |
|---|---|
| The affected-tests map misses a test | doubt runs everything; T3 is complete; the map is rebuilt every T3 run |
| A skipped check passes on GitHub | the required check names stay and always report; only the work behind them narrows |
| A deletion elsewhere leaves a line uncovered | the four whole-layer floors stay at T3 |
| The hook is Claude-only | the same command runs at T1 and T2, so the hook is a convenience, never the only gate |
| Faster tests lose coverage of real probes | real-probe tests stay, marked, at T3 |

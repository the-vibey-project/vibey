---
name: vibey-quality-gates
description: The 7-gate CI sweep (ruff check, ruff format, mypy, per-layer coverage × 8, lint-imports, bandit, pip-audit), what each gate catches, the other CI jobs, and the shape gate.
allowed-tools: Bash
---

# vibey quality gates

CI runs a 7-gate sweep over the root `vibey` package, split over two jobs in
`.github/workflows/ci.yml`: `lint` (named "Lint and static gates": Gates 1, 2, 3, 3b and 5
with the corpus index and TypeScript artifact checks) and `gates` (the test run, Gate 4,
bandit and pip-audit). The same gates run again on the two default operating systems, as
`gates (Arch Linux)` and `gates (macOS)` (sub-doctrine 8.h; ADR-0130). **All seven must pass** — together with the other CI
jobs below — before a PR can merge. Run them locally with
`pre-commit run --all-files --hook-stage pre-push` (a plain
`pre-commit run --all-files` runs only the ruff hooks) or individually:

## Gate 1: ruff check

Linter. Catches unused imports, undefined names, syntax errors, and common
anti-patterns.

```bash
uv run ruff check .
```

Root ruff covers `src/**/*.py` and `tests/**/*.py`, so it lints every context of the one
package.

## Gate 2: ruff format --check

Formatter. Ensures consistent code style across the repo. Fails if any file
would be reformatted.

```bash
uv run ruff format --check .
```

To fix: `uv run ruff format .`

## Gate 3: mypy --strict

Type checker. Enforces `--strict` mode across `src/vibey/`. Catches type
errors, missing type annotations, and `Any` usage.

```bash
uv run mypy --strict src/vibey
```

Gate 3b runs the same checker over the other declared trees (`scripts/` and the storm
tools), read from `[[tool.vibey.static_gates]]`:

```bash
uv run python scripts/static_gates.py
```

## Gate 4: pytest per-layer coverage (100%)

One test run produces a combined `.coverage` file; eight per-layer reports
(`domain`, `application`, `infrastructure`, `cli`, `capabilities`, `jsonrpc`, `mcp`, `bootstrap`)
enforce 100% branch coverage; `tui` is the one recorded exemption. Each must pass or the build fails.

```bash
uv run pytest -q -p no:cacheprovider --cov=vibey --cov-branch --cov-report=
uv run coverage report --include='src/vibey/domain/*' --fail-under=100
uv run coverage report --include='src/vibey/application/*' --fail-under=100
uv run coverage report --include='src/vibey/infrastructure/*' --fail-under=100
uv run coverage report --include='src/vibey/cli/*' --fail-under=100
uv run coverage report --include='src/vibey/capabilities/*' --fail-under=100
uv run coverage report --include='src/vibey/jsonrpc/*' --fail-under=100
uv run coverage report --include='src/vibey/mcp/*' --fail-under=100
uv run coverage report --include='src/vibey/bootstrap/*' --fail-under=100
```

**Why per-layer, not aggregate?** Because `domain/` is the safety-critical
layer and must never drop below 100%. An aggregate gate would allow a 95%
domain to hide behind a 100% infrastructure. See ADR-0023.

A run that selects no `integration` test needs no PostgreSQL: `tests/conftest.py` builds a
database only when a selected test is marked `integration`, and the other seams have
in-memory fakes. A full run selects those tests, so it needs a server. Every root `pytest`
run also takes the machine's one test lock (`vibey_harness_route = "locked"`, sub-doctrine
8.e), so a second run waits for the first. See the `vibey-testing` skill.

## Gate 5: lint-imports

Onion architecture enforcer. Verifies dependencies point inward only, and
that `domain/` imports nothing but stdlib.

```bash
uv run lint-imports
```

If it fails, the error names the contract and the violating import. The contracts in
`.importlinter` are **generated** from `[tool.vibey.layout]` in `pyproject.toml`
(`uv run python scripts/importlinter_contracts.py check` fails on drift; `render` rewrites the file):
the onion, the context edge table, and the declare-only rule that keeps each `interfaces/` folder
from importing its consumers (ADR-0115, ADR-0118).

The shape of the tree is one more gate: `uv run python scripts/source_shape.py` is silent when
every file holds one class, every behaving class sits behind its interface, no module-level
function remains and every `__init__.py` is empty (ADR-0117).

See the `vibey-architecture` skill before fixing a violation.

## Gate 6: bandit

Security linter. Scans for common security issues: hardcoded passwords, SQL
injection, insecure temp files, weak crypto, shell=True, etc.

```bash
uv run bandit -q -c pyproject.toml -r src/vibey --exclude src/vibey/infrastructure/gh,src/vibey/cli/gh,src/vibey/infrastructure/bootstrap
uv run bandit -q -c pyproject.toml -ll -s B101,B404,B603,B607 -r src/vibey/infrastructure/gh src/vibey/cli/gh src/vibey/infrastructure/bootstrap
```

## Gate 7: pip-audit

Dependency vulnerability scanner. Checks for known CVEs in pinned
dependencies.

```bash
uv run pip-audit
```

The npm lockfiles (the root workspace) get the same gate from
`vibey-gh advisory-check` in the `lint` job:
`npm audit` at `[advisories] audit_level` (high), less the declared exceptions in
`.github/advisory-exceptions.toml`. An exception is never a silent skip: it names one
advisory, package and workspace, records why the vulnerable code is not reached, and
expires within `max_exception_days` (30). Every run prints each exception it honours and
until when, and fails when one has expired, matches nothing (remove it), or its package has
a patched release (take the fix). The file is a protected path, so accepting a risk takes the
code owner's approval and a human merge. An outage of the advisory service itself is handled
separately: `on_unavailable = "fail"` is the default, and this repository sets `"warn"`, so a
nonresponsive endpoint prints `::warning::` naming the workspace and the reason and continues
unaudited; a real advisory, a malformed report or a missing lockfile still fails.
`SECURITY.md`, "Dependency advisories", has the rest.

## The gate ladder

`[gates]` in `.vibey-gh.toml` declares five levels, each holding the one below (ADR-0120):
commit, push, feature (PR into a feature branch), integration (PR into `develop`) and release
(PR into `main`, pushes, the nightly, dispatches). The pre-push hook, the CI `plan` job and
`vibey-gh gates list` read it. CI runs the suite in `Test shard i/4` jobs (`VIBEY_SHARD`);
`gates` stays the required check and combines their coverage.

## Hook diet

The seven gates are split across git hook stages so commits stay fast
(`.pre-commit-config.yaml`):

**Pre-commit stage** (runs on every `git commit`):
- ruff (`--fix`) + ruff format, on changed files

**Pre-push stage** (runs on every `git push`; the `push` level of the ladder, ADR-0120,
`scripts/prepush_tier.py`, which runs the static checks beside the tests):
- `vibey-gh cover-changed --run-selection`: the tests the change can affect (the whole suite for any
  doubt, or when no affected-tests map exists) with branch coverage; a changed line or branch nothing
  covers fails the push, and a push never passes having run nothing
- lint-imports
- mypy --strict `src/vibey` when a file under it changed, and `scripts/static_gates.py` when other
  Python changed
- Not in the push any more: the four per-layer 100% reports, bandit and pip-audit. The `gates` job
  enforces them on a push to `develop` or `main`, a pull request into `main`, the merge queue, the nightly
  and a dispatch, and on a pull request into `develop` whose selection cannot narrow its change
  (ADR-0023, amended 2026-12-19). `VIBEY_PREPUSH_FULL=1 git push` runs them locally, as the hook used to.
- With no affected-tests map the hook says so and prints the one command that builds it
  (`uv run --extra dev vibey-gh test-impact build`); it does not build one inside a push.

**Commit-msg stage**: Conventional Commits enforcement.

**Pushing**: push through the push gate, never with a bare `git push`. Run
`python3 <storm>/tools/push_gate.py run -- git push origin HEAD:<branch>`, or from a
checkout with no storm, set `VIBEY_PUSH_LOCK=<dir>` and run the tracked
`docs/plans/qwenstorm-3.0.0/tools/push_gate.py`. It lets one pre-push run happen at a time
across every lane on the machine. Exit 124 (`reaped: hang`) means the reaper stopped a hung
gate run; it is not a test failure. CONTRIBUTING.md, "Pushing in this repository", has the
rest.

Install all three hook types once, then the provenance hooks, with one idempotent
command (the order matters, because `pre-commit install` refuses to run while
`core.hooksPath` is set, and the command does it in that order):

```bash
uv run --extra dev vibey-gh setup
```

`vibey-gh install` points `core.hooksPath` at `.githooks`. The tracked shims there
(`pre-commit`, `commit-msg.local`, `pre-push.local`) chain back to the framework
through `git rev-parse --git-common-dir`, so one install covers the main checkout
and every linked worktree (`git worktree add`). If a shim prints
`warning: the pre-commit framework's <stage> hook is not installed`, the commit or
push went ahead but none of that stage's gates ran. Run them by hand before you push.

## The other CI jobs

`ci.yml` declares its check jobs for every push to `develop`/`main` and every pull request (which of them
run, and on how big a matrix, is the `plan` job's call: see below the table). The table
below lists the Python and deployment gates; the others are `noloss` (the no-loss
property suite at 10,000 examples), `postgres-compatibility` (the database suite on
PostgreSQL 14 to 18) and the other jobs:

| Job | What it checks |
|---|---|
| `uv-lock` | `uv lock --check`. `gates` depends on it. The lock carries vibey's own version, so a version bump without `uv lock` fails here first. |
| `gates`, `gates (Arch Linux)`, `gates (macOS)` | The seven gates above, on Ubuntu (the required check), Arch Linux and macOS: every change is proven on both default operating systems (8.h). Their tests run in `Test shard i/4` jobs, one set per OS, and the gate job combines the coverage. All three give the suite PostgreSQL 17 (macOS from Homebrew); only the Ubuntu jobs start a RabbitMQ, so the broker tests skip on the other two. A pull request into a feature branch runs only `gates`. `postgres-compatibility` runs the database tests on PostgreSQL 14, 15, 16, 17 and 18. |
| `python-compatibility` | The whole suite once per Python (3.13 and 3.14; `gates` is 3.12), no coverage floors. |
| `image`, `image-arm64` | Build `deploy/docker/Dockerfile` for amd64 and (on an arm64 runner) arm64; `image` asserts each `Image contract - …` step: the entrypoint runs, it runs as non-root uid 10001, it has no compiler/uv/pip, migrations ship in the image, and every console script is on PATH. |
| `chart` | Render-only: `deploy/helm/golden/render.sh` runs `helm lint --strict` and `helm template` for each profile (defaults, `ollama.enabled`, the GPU + gptossloop wiring with qwenloop switched on beside it, and the KEDA query unbound and bound to a project) and diffs each render against its committed golden under `deploy/helm/golden/`, with helm pinned. After an intended chart change, regenerate with `deploy/helm/golden/render.sh --update`. |
| `cluster-smoke` | Helm install of `deploy/helm/vibey` on minikube. Each `Contract - …` step asserts one cluster behaviour: all sovereign surface deployments become Available; the forge surface is Forgejo, configured by FORGEJO__ variables; an upgrade never silently deletes the old Gitea volume; the operator marks every VibeySurface Ready; a scaled-down surface is reported Degraded, then recovers; every surface lane becomes Available; every surface lane answers a ping from the worker pod; a projectless worker parks instead of crash-looping; the worker picks up a project created in-cluster; the worker's role cannot rewrite the ledger; the broker enforces the declared consumer timeout and the reaper's policy; the ScaledObject reconciles against real Postgres; a worker drains promptly on SIGTERM (ADR-0025, ADR-0026). |

Which jobs run is decided by the `plan` job (`vibey-gh ci-areas` over `.github/ci-areas.toml`
and `.github/ci-matrices.toml`). A pull request into `develop`, or a push to it, runs `uv-lock`,
`plan`, `lint`, `gates` and only the jobs its diff can affect, on the pull-request rows.
Develop has no merge queue. A pull request into or a push to `main`, and the nightly `schedule` (06:17 UTC on
develop's tip; GitHub runs a cron on the default branch only) run every job on the full matrix.
The nightly is skipped when develop's tip is the head of the last green scheduled run
(`vibey-gh ci-nightly last-green`; a skipped nightly reads green in `ci-result`), and a red one
keeps one tracking issue open (job `nightly-report`, `vibey-gh ci-nightly report`).

Other workflows also gate a merge: `provenance.yml` (runs on every push and PR),
and `pr-evaluate.yml`, which re-evaluates a PR each time `CI` or `Provenance`
completes and dispatches `pr-review.yml` for the review (`[pr_automation] scan_workflows` in `.vibey-gh.toml`) and hands ready
PRs to `merge-train.yml` (see the `vibey-releasing` skill).

## One package: no per-tenant gates

There is one `pyproject.toml` and one gate set (ADR-0115, ADR-0116). The former tenants are
contexts of the `vibey` package, so ruff, `mypy --strict src/vibey`, `lint-imports`, bandit and the
eight floors above cover them, and their tests live under `tests/<layer>/<context>/`. Bandit carries
the posture the tenants had (`[tool.bandit]` in `pyproject.toml`; the gh and bootstrap contexts run a
second pass with `-ll`). The one Python matrix is `gates` on 3.12 plus `python-compatibility` on
3.13 and 3.14.

vibey-gh's tests drive real git history and shell out to `gh`, so they need both on `PATH` and a
full clone -- a shallow one fails. Tests that leave the machine (a real package index, a real
remote) carry `@pytest.mark.network` and are **skipped unless `VIBEY_GH_NETWORK_TESTS=1`**: the
marker declares, `tests/conftest.py` does the skipping, so a plain offline run reaches the floor
with no flag to remember. Every branch a `network` test touches must also be reachable offline.
Ask for them by name where an index is reachable:

```bash
VIBEY_GH_NETWORK_TESTS=1 uv run pytest -q -m network --no-cov
```

CI runs that on one row with `continue-on-error`: it reports on somebody else's service, so it
must never gate a merge.

## Where work lives, and how often it is saved

Keep every clone and worktree on storage a reboot keeps (sub-doctrine 10.h, ADR-0057). Never
use `/tmp`, `/private/tmp`, `/var/tmp`, `/var/folders`, `/dev/shm`, `/run/user` or `$TMPDIR`:
the OS empties them. On 2026-09-24 a reboot emptied `/private/tmp` mid-storm and took every
uncommitted worktree, measurement and draft with it. Worktrees go in the storm home:
`VIBEY_STORM_HOME`, else `~/git/vibey-storm` on macOS, `$XDG_DATA_HOME/vibey/storm` (else
`~/.local/share/vibey/storm`) on Linux.

```bash
python3 docs/plans/qwenstorm-3.0.0/tools/storm_durability.py status   # durable or not
git worktree add "$(python3 docs/plans/qwenstorm-3.0.0/tools/storm_durability.py worktree fix-x)" \
  -b fix/x origin/develop
```

- Commit as soon as a change is coherent, not when it is finished.
- Push work in progress to a draft PR (`gh pr create --draft`) at least every 30–45 minutes;
  the merge train never merges a draft, and the pre-push gates still run.
- A long measurement writes each step as it finishes and resumes (`StepJournal` in
  `docs/plans/qwenstorm-3.0.0/tools/storm_checkpoint.py`).
- The storm tools refuse volatile storage with exit 78 and name the key to change.
  CONTRIBUTING.md, "Where your work lives", has the rest.

## What each gate catches

| Gate | Catches |
|---|---|
| ruff check | Unused imports, undefined names, syntax errors, anti-patterns |
| ruff format | Inconsistent code style |
| mypy --strict | Type errors, missing annotations, `Any` usage |
| pytest (per-layer 100%) | Untested branches, logic errors, regressions |
| lint-imports | Onion violations, forbidden imports |
| bandit | Security issues, hardcoded secrets, insecure patterns |
| pip-audit | Dependency CVEs |

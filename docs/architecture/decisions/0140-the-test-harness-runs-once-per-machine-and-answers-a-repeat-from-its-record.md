# 0140 — The test harness runs once per machine: a run is keyed by what it tests, answered once while valid, and parked when it dies

**Status:** proposed — needs operator ratification; merging this record ratifies it · **Date:** 2026-12-27 ·
**Cites:** sub-doctrines 8.c, 8.e, 8.g, 10.e, 10.f, 12.c; ADR-0002, ADR-0024, ADR-0028, ADR-0044, ADR-0120, ADR-0128 ·
**Issue:** [#1033](https://github.com/the-vibey-project/vibey/issues/1033) ·
**Evidence:** `develop` at `5ef08143e`, read 2026-12-27

**Bottom line:** one test run at a time on a machine, held by a file lock that both backends
share. A repeat of the same run is answered from its record while the record is valid. A run that
crashes, overruns or cannot be executed is set aside with its evidence until a person grants it
again. This record implements the ratified sub-doctrine 8.e and adds no rule.

The code and the CI workflow cite this design as **ADR-0045**: it was written as a draft under
that number, and 0045 was then taken by
[an unrelated record](0045-fitted-to-the-iron.md). Read those citations as this record. The draft,
with its reasoning at length, is `docs/plans/qwenstorm-3.0.0/specs/ADR-test-harness-queue.md`;
where the two differ, this record describes what was built.

"Test harness" here is the thing that executes test runs. It is not the two-mode *live* harness
of [ADR-0030](0030-two-mode-live-harness.md).

## Context

A commit hook, an engine session, CI and a person could each start pytest on one machine at the
same time. Two coverage runs in one directory consumed each other's `.coverage.*` shards, and a
model's shell killed long runs whose work was then lost. Sub-doctrine 8.e answers this: one
instance, fed by a queue, idempotent, with dead letters.

## Decision

1. **One run per machine.** Every run holds an exclusive `flock` on `<state_dir>/machine.lock`,
   and the descriptor is passed to the run's child, so the lock lives as long as the last process
   of the run. A lock holder that finds an attempt recorded `running` therefore knows that its
   recorder is dead. Concurrency is deliberately not a key; 8.e fixes it at one.
2. **Two backends, one store.** `[test_harness] backend` is `auto`, `local` or `rabbitmq`.
   `rabbitmq` puts the request on the machine's quorum queue, consumed one delivery at a time by
   `vibey test-harness serve`. `local` spawns a detached `vibey test-harness execute` that waits
   on the lock. `auto` uses the queue only when a broker URL is configured and a service consumes
   the queue, and otherwise says why it used `local`. Both backends write one file store under
   `state_dir`.
3. **A run is identified by what it tests.** The key is a SHA-256 over the working-tree digest
   (tracked, modified and untracked-but-not-ignored files), the selection (command, arguments,
   coverage gates) and the environment (interpreter, installed distributions, test database
   version, digests of the passed variables). Outside a git work tree nothing is reused.
4. **Answered once, while valid.** A passing result is reused for `pass_ttl_seconds`, a failing
   one for `fail_ttl_seconds`. A key that has both passed and failed is contradictory evidence:
   it runs again and is marked flaky (10.f). `--fresh` always runs. A run during which the tree
   changed, or whose selection reads pytest's cache (`--lf` and the like), is not reusable.
5. **Dead letters are parks.** A run that crashed, timed out or could not be executed is written
   to `<state_dir>/dead/` with its evidence, and its key answers `parked` without running until
   `vibey test requeue RUN_ID`. Retention never prunes an unanswered one. With `rabbitmq` the
   request also goes to a dead-letter queue, which the service drains into the same records.
6. **Coverage belongs to the run.** `COVERAGE_FILE` points into the run's own directory, gates are
   checked inside the run, and a kept `.coverage` is copied back to the caller's directory.
7. **What routes through it.** The pytest plugin (`vibey_harness_route`, an ini key that
   `VIBEY_HARNESS_ROUTE` overrides) is `off`, `locked` (take the lock, run here, record nothing)
   or `queue` (make the run a harness request). This repository's `pyproject.toml` sets `queue`.
   CI's suite jobs call `vibey test run --backend local --fresh`, because a verifier produces its
   own evidence. The push gate's affected-tests selection and the Python-compatibility job use
   `locked`. Engine environments carry `[test_harness] route_engines` and a wait shorter than the
   engine's shell limit. The chart runs one `test-harness` Deployment unless
   `testHarness.enabled` is `false`.
8. **Every key is configurable** under `[test_harness]`
   ([configuration reference](../../reference/configuration.md#test_harness)), and each run is
   measured (8.g).

## Where this is weaker than 8.e's words

These are stated so the operator ratifies them knowingly, or asks for them to change.

- **No bus, no bus queue.** With the `local` backend, the "queue" is the set of processes waiting
  on the lock. It has no order.
- **A missing prerequisite degrades to a direct run.** When the pytest plugin finds `state_dir`
  unwritable or the test command not on `PATH`, it prints that it is running directly, neither
  serialised nor recorded, so that a fresh clone can still run its tests.
- **The lock is advisory.** `VIBEY_HARNESS_ROUTE=off`, `-p no:vibey_harness_route`,
  `git push --no-verify`, a test command that is not pytest, and a project without vibey installed
  are outside it.
- **The broker can execute.** Anyone who can publish to the machine's queue can make it run the
  configured command in any directory under `[test_harness] root`, whose default is `/`. The
  command never comes from the message, and only `pass_env` variables are accepted. Narrow `root`
  where the broker is shared.

## Alternatives rejected

- **A file lock alone.** It serialises, but gives no idempotency, no evidence and no dead letters.
- **A queue without a machine lock.** A local requester and the service could run at once.
- **A `pytest` or `uv` shim on `PATH`.** `uv run` puts the project's environment first, and
  `python -m pytest` bypasses it.
- **PostgreSQL as the store.** The records are per machine, and a push must not need the
  operator's database.
- **`human_gate` rows for dead letters.** A test run belongs to a checkout, not to a project.

## Consequences

A second run waits, including a one-test run behind a full suite. A queued run sees only the
variables `base_env` and `pass_env` name. A cached pass is only as good as its key: what the key
cannot see (the kernel, the clock, other network services) can drift until the record expires.

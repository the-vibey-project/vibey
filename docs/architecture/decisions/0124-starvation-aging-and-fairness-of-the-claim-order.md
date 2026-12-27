# 0124 — Starvation, aging and fairness of the claim order

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** ADR-0002, ADR-0044, ADR-0054; sub-doctrines 8.c (`docs/governance/doctrines.md:270`), 8.g (`:402`), 10.f (`:594`), 12.c (`:656`) ·
**Issue:** [#830](https://github.com/the-vibey-project/vibey/issues/830), from #301

## Context

Paths are under `src/vibey/`.

- The claim order is one constant: `bump_seq ASC NULLS LAST, priority DESC, run_after ASC, id ASC` (`infrastructure/engine/repositories/job_repository_support.py:52`).
- A claim takes one row of one project with `FOR UPDATE SKIP LOCKED` (`infrastructure/engine/repositories/postgres_job_repository.py:192-212`).
- A multi-project worker asks for projects ordered by the same key over each project's head job (`postgres_job_repository.py:221-233`) and serves the first that yields a claim (`application/engine/services/multi_project_worker.py:69-74`).
- Enqueue writes no `priority` (`postgres_job_repository.py:96-98`), and the column defaults to 0 (`infrastructure/engine/db/migrations/0003_job.sql:12`). Only a granted bump reorders work (ADR-0054, `docs/architecture/decisions/0054-a-bumped-job-runs-next.md:91`).
- The index `job_claim` (`0003_job.sql:32`) predates the bump; 0014 rebuilt it on the new key.
- A failed attempt returns with a later `run_after` (`postgres_job_repository.py:275`), a deferral with the time it was given (`:315-333`), and a reaped lease with `greatest(run_after, now())` (`queue_reap_store_support.py:69`). Each goes to the back.
- The job dispatch envelope for RabbitMQ exists (`domain/engine/services/job_dispatch.py`), and `queue.backend` accepts `rabbitmq` (`domain/engine/services/config.py:111`), but the only job repository built is PostgreSQL's (`bootstrap/engine/services/postgres_resources_factory.py:159`). RabbitMQ dispatch of jobs is design, not behaviour.
- The paper states the order under *Queue semantics* (`docs/paper.md:1066`).

So the premise "strict priority can starve a low-priority job" no longer holds as written: there are two classes in practice, bumped and not.

## Model: PostgreSQL claim

Let `B` be claimable bumped jobs and `U` claimable un-bumped jobs, `c` the workers, `E[S]` the mean service time (finite), and `μ = c / E[S]`. `B` is served first, first bumped first. `U` is served oldest `run_after` first, only when `B` is empty. No claim preempts a running job. `SKIP LOCKED` lets a later row overtake one only while another transaction holds its lock. A job with an unfinished dependency is not claimable.

## Model: RabbitMQ dispatch

This models ADR-0044, which is proposed and not implemented. A message points at a `job` row; a consumer takes deliveries with prefetch equal to worker parallelism and claims the row with a fence (`docs/architecture/decisions/0044-job-queue-port-and-loop-services.md:245`). Order is first in, first out by dispatch time among due messages of one project's queue; `priority > 0` maps to the higher of two quorum-queue levels, best effort (`:316-320`). No job has a priority above 0, so one consumer at prefetch 1 sees plain publish order, with retried and deferred messages re-entering from the wait tiers at the back. ADR-0044 predates ADR-0054 and says nothing about where a bump goes.

## Starvation analysis

**PostgreSQL, un-bumped job `j`.** `j` waits without bound if, and only if in the long run, bumped arrivals take all capacity:

    λ_B ≥ μ

where `λ_B` is the sustained rate of newly bumped work, counting the dependencies a bump pulls in. Below that rate `B` empties again and again. Within `U` there is no ordering starvation: only jobs with an earlier `run_after` precede `j`, a set that is finite and cannot grow, because new and returning jobs get later times. With `λ_B < μ` and `N` jobs ahead, the expected wait is about `N · E[S] / (c · (1 − λ_B/μ))`. It grows with backlog and stays finite. This is an approximation, not a proven bound.

**PostgreSQL, bumped job.** First in, first out: bounded by the bumped jobs ahead of it.

**RabbitMQ (as designed), within one project.** First in, first out, so no ordering starvation. If two priority levels were in use, a normal message would wait unboundedly if `λ_high ≥ μ` under a strictly preferential delivery; how quorum queues share between levels is not settled here.

**Not ordering starvation.** A job deferred for capacity gives its attempt back and can be deferred again indefinitely; it waits on capacity, which outranks any claim of completion, and no ordering policy changes that. A job behind a failed dependency is never claimable.

**Across projects.** The multi-project worker follows the global order, so one project's backlog delays another's newer jobs but cannot exclude them. A worker scoped to one project isolates it. Under ADR-0044 each project has its own queue and the share between queues is unspecified.

**Redelivery and leases** move a job to the back, never ahead. `max_attempts` bounds how often.

## Options considered

| Option | Starvation | Invariants |
|---|---|---|
| i. Keep the order; state the limit | Only `λ_B ≥ μ`, which takes the granted operator's own bumps | Unchanged |
| ii. Aging: un-bumped work rises with wait at a declared rate | Bounded | Breaks ADR-0054's "bumped runs next"; the order now depends on the clock |
| iii. Weighted fair queuing across classes | Bounded share | Same conflict; more state to replay |
| iv. Per-priority queues with a guaranteed share | Bounded share | Same conflict; fits RabbitMQ better than SQL |

All keep jobs idempotent under replay, since they change which job is claimed and not how it settles, and none touches capacity outranking completion.

## Decision

**Option i.** The only source of starvation is the operator's own sustained bumping, which is a choice the operator can see and undo; aging would silently overrule it. State the inequality in the paper, and measure waiting time and `λ_B / μ` (8.g). Revisit if a measurement shows un-bumped work waiting while nobody meant it to.

For RabbitMQ: before the job backend ships, it must say how a bump reorders dispatch and prove that order, or `queue.backend = "rabbitmq"` must refuse a bump out loud.

## Consequences

- No code and no behaviour change now.
- A sustained bump can hold other work indefinitely; that is stated, not hidden.
- The paper must say which backend its order describes.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Files |
|---|---|---|---|
| claim-order-sim | Deterministic simulator | Seeded, stdlib, inputs: arrival trace (time, class, service, dependencies), workers; asserts un-bumped jobs are served in `run_after` order, that every job finishes when `λ_B < μ`, and that an un-bumped job is never served when `B` never empties | `tests/domain/test_claim_order_simulation.py` |
| claim-wait-measure | Waiting time and bump share | 8.g measurement | handler, test |
| bump-on-rabbit | Bump under dispatch | Before the RabbitMQ job repository | ADR amendment, test |
| paper-queue-order | State the bound | One paragraph | `docs/paper.md` |

## Open decisions for the operator

From #301, word for word and not answered:

4. > **Paper cutoff versus substrate churn:** should the paper describe the system as of a
   > fixed release (for example the first release with RabbitMQ dispatch), or keep
   > chasing develop?

## Verification owed

- How RabbitMQ 4 quorum queues share delivery between the two priority levels.
- Delivery order across several project queues on one consumer.
- Where a redelivered or dead-lettered message lands relative to waiting ones.
- The waiting-time approximation, against the simulator and real ledgers.

# 0133 — Every sovereign surface runs in one lane fed by the bus, and its cache cost is measured

**Status:** proposed, awaiting the operator's merge and the two benchmark runs · **Date:** 2026-12-26 · **Cites:** sub-doctrines 8.c, 8.e, 8.f, 8.g, 10.f, 12.c ·
**Related:** ADR-0042, ADR-0044, ADR-0045, ADR-0094 · **Issue:** [#1021](https://github.com/the-vibey-project/vibey/issues/1021)

**Owes:** the two benchmark runs named under *Measured cache cost*, the operator's decision on them, and a
green cluster smoke in `queue` mode. The change that makes `queue` the default was written at the
operator's direction on the estimates below, to be confirmed. It was to merge only after these were in;
it merged without the runs on 2026-12-27
([#2743](https://github.com/the-vibey-project/vibey/pull/2743)), so they are still owed.

## Context

Sub-doctrine 8.f, ratified, says every sovereign surface is reached through a single lane per
deployment, driven by the bus, and that the cost of routing the cache that way is measured and published
with the design that carries the rule. The design was drafted as
[`docs/plans/qwenstorm-3.0.0/specs/ADR-surface-lanes.md`](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/qwenstorm-3.0.0/specs/ADR-surface-lanes.md)
under the number 0047, which this tree gives to another record. ADR-0094 carries the operator's
acceptance of the cost as the draft estimated it, and was written before the lanes were built. This record lands the design as built. The draft keeps
the full argument, the protocol and the rejected alternatives; where it and the code differ, the code is
what runs.

## Decision

Each surface has one lane, `vibey surface serve <name>`, which holds that surface's credentials and its
adapter and is the only thing vibey sends to the surface. A caller publishes the operation to the lane's
queue and, where it needs an answer, waits for the reply. An operation that cannot be completed and that
nobody would otherwise see is dead-lettered with redacted evidence. A send that cannot be deduplicated by
its backend and whose outcome is unknown is parked for a person, never repeated. The bus is exempt, as
8.f says.

`[surfaces] transport` (`VIBEY_SURFACES_TRANSPORT`) chooses `queue`, the default, or `direct`, the
opt-out. `direct` calls the adapter in process, does not hold 8.f, and logs that once a real surface is
configured. `queue` with no AMQP URL fails at start.

## Lanes

The surfaces that have a lane are `tracker`, `docs`, `secrets`, `files`, `email`, `sms`, `messaging`,
`configuration`, `cache`, `blob` and `siem`. `configuration` is configured by the `[config_store]` table.

The work was cut into the `surfaces-*` slugs listed, with their order, in
[`specs/surfaces-queue.txt`](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/qwenstorm-3.0.0/specs/surfaces-queue.txt).
The last two, `surfaces-default-flip` and `surfaces-docs-flip`, landed together
([#1022](https://github.com/the-vibey-project/vibey/issues/1022),
[#1023](https://github.com/the-vibey-project/vibey/issues/1023),
[#2743](https://github.com/the-vibey-project/vibey/pull/2743)).

## Implementation decisions

Choices the build made where the draft was silent or said otherwise:

- The lane's lease is held on its own connection that does not reconnect by itself (`aio_pika.connect`,
  not `connect_robust`), so a lost connection cannot quietly take the lease back.
- The lease has its own interface (`AmqpLeasesInterface`), apart from the AMQP client.
- `[surfaces]` gained `adapter_timeout_seconds`, which bounds each adapter call, and `dead_drain_batch`,
  which bounds one reconciliation pass, and `lane_retune_seconds`.
- An unknown outcome is dead-lettered even when a caller is waiting for the reply, because only a person
  may grant it again.
- The lane records an operation on the ledger before it acknowledges the delivery. A crash in between
  repeats a record and never loses one (7.c).
- The surface ports carry no project. A caller scope (`SurfaceCallerScope`) carries it beside the call,
  and the ledger events `SurfaceOperationRecorded`, `SurfaceOperationParked` and
  `SurfaceOperationRequeued` are written for that project.
- The reconciler tells the lane's own evidence from a request the broker dead-lettered by the message
  type, and reads the reason for the latter from its body: the wrong surface, or past the delivery limit.

## Estimated cost of queue mode (ESTIMATE, not measured)

Added on 2026-12-27 at the operator's direction: come up with estimates, write the code, confirm later.
Nothing in this section is a measurement or evidence that any condition is met.

**Method.** Count the round trips in the code (`SurfaceLaneClient`, `SurfaceRequestDispatcher`,
`CacheLaneHandler`) and price them with the draft's §10 figures. The Redis figures it uses were measured
on 2026-09-22 (Redis 8.8.0, macOS arm64); every AMQP figure is assumed: 50 to 100 µs for each client
publish or deliver step, 30 to 100 µs for each broker hop, 1.5 to 5 ms at p50 and 5 to 20 ms at p99
for a publisher-confirmed persistent publish to a quorum queue (a disk sync).

| operation, caller's view | what it adds over `direct` | p50 | p99 |
|---|---|---|---|
| read, memo hit | two unconfirmed publishes and two deliveries (request, reply), the JSON codec | 0.4 to 1.0 ms | 2 to 5 ms |
| read, memo miss | the same, plus one pipelined `GET`+`PTTL` that reads may share | 0.5 to 1.1 ms | 2 to 5 ms |
| write awaiting its answer | a confirmed persistent publish to the quorum queue, one delivery, the reply; guarded operations also write an intent row | backend time plus 2 to 6 ms | backend time plus 7 to 25 ms |
| one-way send (`email`, `sms`, `messaging`, `siem`) | the caller pays the confirmed publish only and no longer waits for the backend | 1.5 to 5 ms | 5 to 20 ms |

For a project's operation the lane also appends one ledger event before it acknowledges. The caller has
its reply by then, so this costs lane throughput, not caller latency. Reads are bounded by one lane
process per deployment, assumed at 5,000 to 15,000 a second.

**Assumptions.** One broker and one Valkey on the caller's host or cluster network; payloads of tens of
bytes; an otherwise idle machine; the Redis protocol timings carry over to Valkey.

**Indicative trial, 2026-12-27.** `scripts/bench_surface_lanes.py --operations 5000`, run twice on one
macOS arm64 laptop that was busy with other work (load average about 14, then 33 to 43, on 10 cores),
against **Redis 8.8.0, not Valkey**, and a local RabbitMQ. It shows orders of magnitude and nothing
more, and it is not one of the runs owed below.

| read, concurrency 1 | load ≈ 14: p50 / p99 | load ≈ 33 to 43: p50 / p99 |
|---|---|---|
| direct | 0.19 / 0.77 ms | 0.29 / 1.4 ms |
| through the lane, memo hit | 0.59 / 2.1 ms | 2.8 / 84 ms |
| through the lane, memo miss | 0.65 / 2.5 ms | 4.0 / 104 ms |

At concurrency 16 the lane served about 1,600 to 1,800 reads a second in the first run and 250 to 300
in the second, with p99 of 64 to 83 ms and 208 to 326 ms. **Both runs fall short of the assumed 5,000
reads a second, and the loaded p99 is far past ADR-0094's "about 5 ms"**, which is the outcome that
record says should reopen the decision. The load makes the trial unfit to settle it either way.

## Measured cache cost (Valkey)

**Owed.** No benchmark result is in the tree, so there is no measured figure to publish (10.f). The runs
are one on macOS and one on Arch Linux, against real Valkey and RabbitMQ:

```bash
uv run python scripts/bench_surface_lanes.py \
  --cache-url redis://localhost:6379/0 --amqp-url amqp://localhost/ \
  --out docs/architecture/decisions/evidence/0133/bench-macos.json   # bench-arch.json on Arch Linux
```

Each run records p50, p95, p99 and throughput for a direct read, a pipelined read, and a read through the
lane with and without a memo hit, at concurrency 1 and 16. When the two files exist, this section gains
a table of them beside the draft's estimates, which ADR-0094 quotes.

**Operator's decision on the cache cost:** ADR-0094 accepts it *as estimated*. The decision on the
measured cost is owed.

## Consequences

- A deployment that sets nothing runs its surfaces through lanes. Upgrading, it needs an AMQP URL
  (`VIBEY_BUS_AMQP_URL` or `[bus] amqp_url`) for every command that opens the application, running lanes
  (`vibey surface serve --all`, or the chart's) for any surface call, and no new cache: Valkey is needed
  only where `[cache]` is configured. `VIBEY_SURFACES_TRANSPORT=direct` restores in-process surfaces.
- Turning the lanes on moves each surface's credentials from the worker to its own lane.
- A lane that is down makes reads fail fast and writes wait.
- `queue` became the default before the measurement above was recorded and accepted. A measured cost the
  operator does not accept means taking that default again.
- **Rule status.** This records mechanism under 8.f, not a new rule, so it owes no sub-doctrine
  (ADR-0020).

## Note, 2026-12-29

A command that only reads the database (`projects`, `queue list`, `status`, `gates`, `cost`,
`ledger show`, `ledger search`) no longer fails when the transport is `queue` and no AMQP URL is
set: it sends nothing, so it needs no lane. `worker` and `serve` still refuse at start.

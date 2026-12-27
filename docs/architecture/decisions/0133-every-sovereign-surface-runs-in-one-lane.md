# 0133 — Every sovereign surface runs in one lane fed by the bus, and its cache cost is measured

**Status:** proposed, awaiting the operator's merge and the two benchmark runs · **Date:** 2026-12-26 · **Cites:** sub-doctrines 8.c, 8.e, 8.f, 8.g, 10.f, 12.c ·
**Related:** ADR-0042, ADR-0044, ADR-0045, ADR-0094 · **Issue:** [#1021](https://github.com/the-vibey-project/vibey/issues/1021)

**Owes:** the two benchmark runs named under *Measured cache cost*, and the operator's decision on them,
before the default transport becomes `queue`.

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

`[surfaces] transport` (`VIBEY_SURFACES_TRANSPORT`) chooses `direct`, the default, or `queue`, the
opt-in. `direct` calls the adapter in process and does not hold 8.f.

## Lanes

The surfaces that have a lane are `tracker`, `docs`, `secrets`, `files`, `email`, `sms`, `messaging`,
`configuration`, `cache`, `blob` and `siem`. `configuration` is configured by the `[config_store]` table.

The work was cut into the `surfaces-*` slugs listed, with their order, in
[`specs/surfaces-queue.txt`](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/qwenstorm-3.0.0/specs/surfaces-queue.txt).
Two of them, `surfaces-default-flip` and `surfaces-docs-flip`, have not been done: the default is still
`direct`.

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

- Nothing changes for a deployment that sets nothing.
- Turning the lanes on moves each surface's credentials from the worker to its own lane.
- A lane that is down makes reads fail fast and writes wait.
- The default does not become `queue` until the measurement above is recorded and accepted.
- **Rule status.** This records mechanism under 8.f, not a new rule, so it owes no sub-doctrine
  (ADR-0020).

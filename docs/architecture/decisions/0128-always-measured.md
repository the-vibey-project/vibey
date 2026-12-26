# 0128 — Always measured: every loop, lane, queue, surface, test run and model records its measurements, and vibey tunes itself from them

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 8.g, 7.c, 10.f, 12.c · **Related:** ADR-0045, ADR-0058, ADR-0074, ADR-0094, ADR-0127 ·
**Issue:** [#525](https://github.com/the-vibey-project/vibey/issues/525) · **Evidence:** `develop` at `c16ddc7c8`; parts below are built and parts are filed and unbuilt, and each is marked

**Owes:** nothing new as conduct. The rule is 8.g, which is ratified (`docs/governance/doctrines.md:402`); this record is its mechanism (ADR-0020).

## Context

8.g: "Nothing runs unmeasured; a component that cannot report its measurements is incomplete." (`docs/governance/doctrines.md:408-409`)

`[telemetry]` builds an in-process tracer and metrics recorder, with OTLP export when `[telemetry.otlp]` is switched on (`docs/reference/configuration.md:1001-1009`). Telemetry is not the ledger.

In the tree now:

- a pure measurement vocabulary, its codec and the `MeasurementRecorded` ledger kind (`src/vibey/domain/engine/models/event_kind.py:180`; [#642](https://github.com/the-vibey-project/vibey/issues/642));
- `MeasurementPort`, `MeasurementSource`, a fan-out over sinks and an in-memory fake (`src/vibey/application/engine/services/measurement_fan_out.py:18`, `tests/fakes/measurement.py:11`; [#643](https://github.com/the-vibey-project/vibey/issues/643));
- an append-only, digest-chained measurement log in `vibey-gh` (`src/vibey/infrastructure/gh/repositories/measurement_log.py`; [#644](https://github.com/the-vibey-project/vibey/issues/644)).

No composition root builds the fan-out yet, so a measurement sent to the port reaches the ledger only once a sink is wired.

## Decision

1. One port, `MeasurementPort`, fed by `MeasurementSource`s and fanning out over sinks. Built.
2. One vocabulary: latency, throughput, queue depth and waiting time, resource use and outcome, recorded as `MeasurementRecorded`. Built.
3. Sinks: the ledger, in the project or a fleet ledger ([#646](https://github.com/the-vibey-project/vibey/issues/646), [#647](https://github.com/the-vibey-project/vibey/issues/647)); the family log for processes without a database ([#648](https://github.com/the-vibey-project/vibey/issues/648)); telemetry beside the ledger ([#656](https://github.com/the-vibey-project/vibey/issues/656)). A `[measure]` table declares where they go and how often samplers run ([#645](https://github.com/the-vibey-project/vibey/issues/645); 12.c). All open.
4. Unmeasured is incomplete: a meta-test fails when a loop, surface, sampler, sink, harness or delivery command reports nothing ([#659](https://github.com/the-vibey-project/vibey/issues/659), open).
5. vibey tunes from evidence, within declared bands: rotation weights, model residency and lane capacity. A default is replaced by a measurement, never by an assumption. Some of this exists for particular surfaces (ADR-0045, ADR-0074); the general rule is not yet applied everywhere.
6. Measurements are published with the decisions they drive, naming object, source and cutoff (10.f), through `vibey measure` ([#653](https://github.com/the-vibey-project/vibey/issues/653), open).

## Consequences

- Every new loop, lane, queue or surface ships its measurements in the same change.
- The cost of measuring is itself measured.
- Until the sinks and the meta-test land, "nothing runs unmeasured" is a rule the tree does not yet enforce.

## Alternatives rejected

- **Measuring only in CI benchmarks:** 8.g says always, as the system works.
- **A third-party monitoring service as the record:** 10.e; the family's ledger is the record and telemetry is only a sink.
- **Sampling a fraction of runs:** the ledger would carry gaps (7.c).

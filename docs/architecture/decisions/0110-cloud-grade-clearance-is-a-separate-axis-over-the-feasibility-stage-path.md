# 0110 — Cloud-grade clearance is its own axis, judged along the feasibility stage path

**Status:** proposed · **Date:** 2026-12-19 · **Cites:** sub-doctrines 7.c, 8.b, 8.g, 10.d, 10.e, 10.f, 10.g, 12.c, 12.d · **Related:** ADR-0016, ADR-0040, ADR-0070, ADR-0086, #134 · **Evidence:** the design spike for sub-doctrine 10.d (issue #714), read at `develop` 6e4af1865 on 2026-12-19

**Owes:** nothing as conduct. 10.d is ratified; this record decides the mechanism that carries it (ADR-0020). Where a choice is the operator's, it is listed under "Operator questions" and **not decided here**.

## Context

Sub-doctrine 10.d binds five things: the system's code must meet ten cloud-computing criteria (availability, reliability, redundancy, elasticity, durability, observability, recoverability, fault tolerance, security, scalability) to pass each transition from install through main validation; a criterion that cannot yet be met carries an explicit, recorded **override** until the state in which it can be executed arrives; a clearance is a claim about a moment and is **re-verified at every transition**; a criterion confirmed no longer met is **automatically overridden** so development continues; and that lapse is **socialized to every reachable agent, loudly**, naming the criterion, its threshold, its current measurement and the bill to restore it. Silence about a lapse is the failure it forbids.

What exists on `develop` (read 2026-12-19):

- **Nothing implements clearance.** The word appears only in `src/vibey_tools/gh/docs/doctrines.md` (a search of `src/` and `tests/` for "clearance" finds that one file).
- **The feasibility engine** (#134), in vibey-gh, `src/vibey_tools/gh/vibey_gh/feasibility.py`: six materials by three properties, eighteen coordinates (`MATERIALS`, `PROPERTIES`, `:76-77`); the nine-stage path from `install` to `main-validation` as data (`DEFAULT_STAGES`, `:253`); a three-valued verdict and a `PipelineVerdict` (`:358`). Its module docstring states the rule this record keeps: **unknown is a value**, never zero and never one, and an unmeasured coordinate "can lower confidence; it can never manufacture a yes".
- **How the conductor reaches it:** `src/vibey/infrastructure/preflight_feasibility.py` is the outer-layer bridge (ADR-0017). It measures **two** of the eighteen coordinates today (`software` availability and `agent` availability, `:73-90`), and `agency` availability only as a shortfall when no engine authenticates.
- **Precedent for pure vibey-gh types inside vibey's domain:** `src/vibey/domain/sabbath.py` imports from `vibey_gh` (`:12-17`), which the canon allows because the package is dependency-free.
- **Precedent for a notice that ends in exactly one record:** `src/vibey/domain/gate_notice.py` (`GateNotified` or `GateNoticeUndeliverable`, with reminders counted from notice 0).
- **A forward-compatible ledger reader:** `EventKind` and `EventKindParser` (`src/vibey/domain/ledger.py:37`, `:212`) return an `UnrecognizedEventKind` carrying the raw text instead of raising.
- **The cost of "the bill" is unknown today.** `vibey-gh estimate` (`operation_estimate.py`) states that paid-lane spend and local generation-seconds do not reach it yet, so its cost is `unknown`.
- **Not on develop:** `StatusClaim` and `MeasurementPort`. Each is named where this record depends on it, and none is assumed.
- **On develop:** a Matrix adapter for the instant-messenger port (`src/vibey/infrastructure/messaging/matrix.py`). Whether a clearance notice can use it as-is, and with what room and credentials, is for the notice's child lane to settle.

## Decision

### 1. Home and vocabulary: vibey-gh owns the pure types, vibey's domain imports them

The types live in vibey-gh, in a new `vibey_gh/clearance.py` beside `feasibility.py`, with an interface beside them (ADR-0016). Reasons: vibey-gh already owns the stage path, the merge train and promote (two of the four transition hooks), it is dependency-free, and 10.e asks for one owner. vibey's domain imports the types the way `sabbath.py` already does. The ledger kinds (decision 4) live in vibey's `EventKind`, because the ledger is vibey's.

All pure, frozen, no I/O and no clock (a reading arrives already measured, with its own `measured_at`):

- **`CRITERIA`**: the ten names as a closed tuple, with a parser that returns an `UnrecognizedCriterion(raw)` for any other text, as `EventKindParser` does, so an older reader survives a newer criterion.
- **`Requirement(criterion, transition, threshold, unit, direction)`**: `direction` is `at_least` or `at_most`; `unit` is text (`ratio`, `seconds`, `count`).
- **`Reading(criterion, transition, value, source, measured_at)`**: `value` is a number or `None` (unknown, never zero). It carries the three things ADR-0040 requires of any status claim: the object (a criterion at a transition), the evidence source, and the observation cutoff. If a shared `StatusClaim` type is built later, `Reading` adopts it.
- **`Override(criterion, transition, reason, lifts_when, recorded_by, automatic, recorded_at)`**: `lifts_when` names a registered detector (decision 4), not free text.
- **`CriterionState`**: `met`, `not_met`, `unknown`, `overridden`.
- **`ClearanceVerdict(transition, states, verdict)`** with `verdict` one of `full` (every criterion met), `overridden` (at least one override in force, every unmet criterion covered), `unknown` (a criterion has no reading and no override).

**Composition with feasibility.** The two verdicts are independent and both reported. Feasibility can stop an operation (it cannot run); **clearance never stops one**, because 10.d says a lapsed criterion is overridden "so development continues regardless". An `unknown` clearance is recorded and noticed, not blocking. An operator who wants a transition to require `full` (for `main`, say) can declare it with a key (decision 4); the default is no requirement.

### 2. The ten criteria are not the eighteen coordinates

The criteria and the coordinates are different axes. The coordinates (materials by availability, stability, reliability) ask whether an **operation can run**; the criteria ask whether **the system's code meets cloud doctrine**. Only two names overlap (availability and reliability), and even those mean different things: a coordinate is about a material's presence, a criterion is about the system's design. Forcing ten criteria into eighteen coordinates would make an invented mapping look like a measurement (10.f), so this record **does not map them**. What clearance shares with #134 is the **stage path** and the **unknown-is-a-value rule**, nothing more.

| Criterion | Measurement source that exists today | If none |
|---|---|---|
| availability | feasibility's software and agent availability (the two measured coordinates) | |
| reliability | none measured; candidate: the review and CI outcomes `vibey-gh review-outcomes` tabulates | unmeasured, because no probe reads a pass rate into a reading |
| security | the CI gates already run at `develop` and `main` (bandit, pip-audit, the dependency and static gates in `ci.yml`), read as pass or fail evidence | readable as pass/fail only; a threshold and a unit are the operator's |
| redundancy | none | unmeasured, because it waits on enough storage resources each holding the whole system, which is 10.d's own example; `vibey state` (ADR-0086) is the nearest mechanism and is a sync, not a replica count |
| elasticity | none; the chart's KEDA scaling (ADR-0025) is declared | unmeasured, because no probe reads scale behaviour |
| durability | none; the ledger is append-only and tamper-evident (`ledger_chain.py`) | unmeasured, because no restore or integrity probe is scheduled |
| observability | none; `src/vibey/infrastructure/otel.py` exports telemetry | unmeasured, because no probe asks whether the exporter is configured and healthy |
| recoverability | none; replay idempotency is tested (`tests/infrastructure/db/test_chaos.py`) | unmeasured, because a test run is not a recorded reading |
| fault tolerance | none; failover and handback are recorded (ADR-0070) | unmeasured, because no probe turns those records into a rate |
| scalability | none | unmeasured, because there is no load measurement |

Eight of the ten are unmeasured today. Each needs a probe lane (child lanes below), and each is named with what it would read, not a guess at a value.

### 3. Transitions and re-verification

The pipeline 10.d names is the **nine stages** feasibility already declares (`install`, `interview`, `feature-branch`, `develop`, `develop-deployment`, `develop-validation`, `main`, `main-deployment`, `main-validation`). This record does **not** add the conductor's six phases as further transitions; they map onto the nine (INTAKE and DESIGN into `interview`, BUILD into `feature-branch`, an approved REVIEW into `develop`, the deploy phases into the `*-deployment` and `*-validation` stages). Where the mapping is imperfect, the child lane that wires the conductor decides, and states what it chose.

The hook that re-verifies at each transition:

| Transition | Hook |
|---|---|
| `install` | the installer |
| `interview`, `feature-branch`, deployments, validations | the conductor's preflight and phase advance, through the existing `preflight_feasibility` bridge |
| `develop` | `vibey-gh merge-train` |
| `main` | `vibey-gh promote` |

**No verdict is cached across transitions.** A clearance is computed from readings no older than `[clearance] max_age_seconds` (an older reading counts as unknown), and the result belongs to that moment only. A release, a branch or a previous pass does not carry a clearance forward ("a claim about a moment").

### 4. Overrides

- **Declared (12.c).** A `[clearance.overrides.<criterion>]` table in `vibey.toml` or `.vibey-gh.toml` with `reason`, `lifts_when` (a detector name), and an optional `transitions` list; each key has an environment override and a default; the table is reviewed in a pull request. Per criterion, `auto_override` (default `true`, as 10.d says) and per transition `require` (default none).
- **Recorded (7.c).** Four new ledger kinds, appended and never edited: `ClearanceOverrideRecorded` (a declared override takes effect), `ClearanceLapsed` (a criterion confirmed no longer met is automatically overridden), `ClearanceRestored` (an override ends because the criterion is met again, or its detector now holds), and the notice pair of decision 5. A correction is a new event that supersedes an earlier one.
- **Detecting that the state has arrived.** `lifts_when` names a **registered detector**, a pure predicate over readings (for redundancy: "at least two independent storage targets each hold a verified full replica"). It is evaluated at every transition. When it holds, the override ends and `ClearanceRestored` is recorded in the same step; an override never lifts on a timer or on someone's say-so.
- **A machine records, it never widens.** An automatic override may only be recorded for a criterion that has no override in force. It cannot extend a human's override in scope or in time, cannot change its `lifts_when`, and a human's override keeps precedence over any lapse recorded beneath it (the reading is still recorded). This is 12.d's narrow reading applied: a grant covers what was named, nothing adjacent.

### 5. The notice

**Where "every reachable agent" is:** the ledger (always); the forge, as a comment on the open pull request, through the adapter the PR automation already uses; the messaging surface, through the Matrix adapter that exists (`infrastructure/messaging/matrix.py`), by way of that surface's lane once it is declared (8.f), so the notice never reaches the homeserver by a side door; and the next handoff briefing.

**Its fields:** criterion, transition, threshold with unit and direction, the current reading with its source and `measured_at`, whether the state is a declared override or an automatic lapse, what ends it (`lifts_when`), and the bill (decision 6).

**Its discipline**, copied from the gate notices: a lapse is notice 0; reminders count up from 1 at `[clearance] remind_after_seconds`, capped at `max_reminders`; every notice ends in exactly one ledger record, `ClearanceNotified` when at least one channel took it, `ClearanceNoticeUndeliverable` (with the reason) when none could, so a lapse nobody could be told about is said once, loudly, not never. The idempotency key is the criterion, the transition, the lapse episode and the notice number, so a replayed job does not notice twice. Every automatic lapse broadcasts; a declared override broadcasts once when recorded and is thereafter a line in each transition's report and in the briefing, not a repeating alarm. A changed measurement inside the same lapse does not re-notify unless it crosses a further declared threshold.

**The briefing.** An open lapse or override is part of the handoff brief. Because the no-loss gate is not negotiable, a brief that omits an open lapse fails it, which is a retry or an escalation, never a silent partial.

### 6. The bill

A bill is a list of items, each `(unit, amount, description, missing_source)` with `unit` one of `dollars` (paid lane), `generation_seconds` (local lane) or `acquisition` (hardware or storage to obtain, a named thing, not a number). It is computed from #134's cost integral once that exists. **Until then every `amount` is unknown and says which source is missing**, as `operation_estimate.py` already does for cost; a bill is never an invented figure (10.f), and "unknown, because paid-lane spend and generation-seconds do not reach the estimator" is a complete and honest bill.

### 7. Measurement

Each criterion's reading goes through `MeasurementPort` into the ledger (8.g) **once that port exists**; it does not on `develop`. Until then a reading is written to the ledger as part of the verdict event, so nothing is lost while the port is built, and the child lane that adds the port moves the write behind it.

## Operator questions

Listed, not decided:

1. May a lapsed **security** criterion ever be auto-overridden? 10.d as ratified says yes with no exception; the mechanism supports `auto_override = false` per criterion, and the default follows the canon.
2. Should "a machine never widens a human's override" be ratified as conduct (an extension of 12.d), or stay a mechanism of this record?
3. Should any transition (`main`, say) require a `full` clearance, making clearance block there? The default is none.
4. **The thresholds themselves.** Each is a judgment (what availability is "optimum for the moment"), so each belongs to the operator; this record supplies the field and no number.
5. Where a verdict reached in CI (`develop`, `main`) is recorded, since vibey-gh runs without the ledger database: in the PR automation's state comment, mirrored to the ledger by the conductor, or sent to the hub. That is a mechanism, so the child lane proposes and the operator reviews.

## Child lanes

Named by purpose, one source file plus its interface and one test file each, filed after this record is accepted (none carries an issue number yet):

1. **The domain types** in vibey-gh (decision 1).
2. **The config table** and its keys, environment overrides and defaults (decision 4).
3. **The ledger kinds** and their parser entries in vibey's domain.
4. **The re-verification hooks**: merge train and promote; the conductor's preflight and phase advance; the installer.
5. **The notice**: forge comment, briefing section, the messaging channel once its adapter exists.
6. **The bill**, after #134's cost integral.
7. **One probe lane per unmeasured criterion** (eight today), each returning a `Reading` with a source.

## How each non-negotiable still holds

- **Never block a worker on a human:** a clearance verdict never parks anything; an override is automatic. An operator question is a `human_gate`, never a waiting thread.
- **Idempotent under replay:** overrides and notices are keyed by criterion, transition, episode and notice number; a replay re-derives the same state and writes nothing new.
- **The ledger is append-only:** a lapse, a restore and a notice are new events; nothing is updated.
- **`domain/` stays pure:** the types take readings already measured and a `measured_at`; no clock and no I/O.
- **A verdict never promotes a run:** a `full` clearance does not complete a run (10.f); and a capacity rejection still outranks any completion claim.
- **The handoff no-loss gate:** an open lapse travels in the brief (decision 5).

## Security impact

A notice carries numbers and source names, never a credential or a private detail; any redaction is itself recorded (7.c). A forged override needs a reviewed change to the declared config or a ledger write, and the ledger is chained and tamper-evident. The one deliberate weakness is that a lapse can be overridden automatically (10.d's own rule); question 1 is where the operator can close it for security.

## Migration

None: nothing computes clearance today. On first enablement, eight criteria are unmeasured, so a repository declares overrides for them (reason "unmeasured, no probe") to see `overridden` instead of `unknown`, and each lifts when its probe lands.

## Consequences

- Clearance is mostly an honesty mechanism for now: it states that eight of ten criteria are unmeasured, loudly and on every transition, which is what 10.f requires.
- It adds a second vocabulary beside #134's, deliberately; the two share the stage path and the unknown rule.
- The bill waits on a cost integral that does not exist, and readings wait on a `MeasurementPort` that does not exist; both are named gaps with a stated fallback.

## Alternatives rejected

- **Clearance as a subsystem separate from #134's stage path:** it would duplicate the nine stages and the unknown rule, against 10.e.
- **Mapping the ten criteria onto the eighteen coordinates:** only two names overlap and they mean different things; see decision 2.
- **Caching a verdict per release or per branch:** 10.d forbids assuming a previous clearance still applies.
- **A silent auto-override:** 10.d forbids silence about a lapse.
- **A timer-based override expiry:** an override ends when its state arrives, not when a clock says so.

## Verification owed at implementation

That `vibey-gh merge-train` and `promote` can call a re-verification and surface its result without the ledger database (question 5); that `lifts_when` detectors compose without hidden state; that every transition name in the config table is one of `STAGE_NAMES`; that the notice's idempotency key holds under a replayed job; and that the briefing section is carried by the no-loss gate, with a test that a brief missing an open lapse fails it.

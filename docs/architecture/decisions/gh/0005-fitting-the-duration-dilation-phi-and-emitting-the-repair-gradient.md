# Fitting the duration dilation phi and emitting the repair gradient

**Status:** accepted: the operator ruled N = 30 (#1561) and ratifies by merging · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 8.g (`docs/governance/doctrines.md:402`), 10.f (`:594`), 10 (`:541`), 10.d (`:570`), 7.c (`:84`), 10.e (`:592`), 12.c (`:656`), 9.c (`:508`); ADR-0017 (one estimator) ·
**Issue:** [#794](https://github.com/the-vibey-project/vibey/issues/794), from #134

## Context

Two halves of the estimator disagree about φ. All paths are under `src/vibey/`.

- The feasibility model says φ is unspecified, so nothing computes `T(o)` or `-∇_d T` (`infrastructure/gh/services/feasibility.py:44-46`), and stability and reliability shortfalls "dilate duration through φ" (`:48-49`). Each coordinate names what would measure it (`:71`).
- The operation estimate refuses the same way: `REPAIR_REASON` (`infrastructure/gh/services/operation_estimate.py:51-55`), emitted as `"repair": {"ranking": None, ...}` (`:118`). Stage durations are `None` (`:46-49`, `:106-109`).
- The delivery forecast applies a configured, unfitted φ: `PhiConfig` (`infrastructure/gh/models/phi_config.py:13-19`), transformed per coordinate (`infrastructure/gh/services/delivery_estimator.py:122`), multiplied together (`:57`) into the time band (`:59-60`), with constants from the config (`cli/gh/services/cli.py:1529-1535`).
- Its "first repair candidates" are the measured coordinates sorted by dilation (`delivery_estimator.py:211-213`). That is a list by value, not a fitted gradient.
- One graded estimator exists: `GradedEstimator.fit/predict/grade/track_record` (`infrastructure/gh/services/graded_estimator.py:28`, `:59`, `:64`, `:69`), one explanatory variable, refusing a negative line (`:54`).
- The forecast's track record grades planned usage per unit of work, not dilation (`delivery_estimator.py:215`).
- Forecasts are recorded in a digest chain (`infrastructure/gh/repositories/delivery_estimate_ledger.py:26-57`), with each coordinate's value, source and φ (`services/delivery_forecast.py:55-66`).
- The billing reader's `elapsed_seconds` is the span between the first and last event it read (`services/billing_ledger_reader.py:92`), not the duration of the work a forecast predicted.
- A projection is never fed back as a measurement (`services/fitloop.py:52-55`).
- The published forecast records no graded track record (`docs/estimate.md:2`, `:16`).

## Options considered

| | Identifiability | stdlib and 10.e | Does the ranking depend on evidence? | What "trusted" can mean |
|---|---|---|---|---|
| A. Keep configured constants | Nothing fitted | Yes | No | Nothing |
| B. One pooled exponent, `ln(T/T0) = b + k·Σz` | Two parameters; works with little data | `GradedEstimator` as it is | No | The duration fit beats φ ≡ 1 |
| C. One exponent per material, ridge toward B | Seven parameters; shrinkage covers thin materials | A small multi-variable fit the estimator must be taught | Yes, between materials | Per material |
| D. One exponent per coordinate (18), non-negative least squares | Needs far more runs than exist | Larger solver | Yes | Rarely reached |
| E. Non-parametric φ per coordinate | Needs the most data; no derivative between bins | Yes | Yes | Rarely reached |

Said plainly: under A or B, with one shared transform, `-∇_d T` orders coordinates by their value alone, whatever the evidence. That does not meet "the gradient, not a heuristic list".

## Decision

**C**, falling back to "no gradient yet" rather than to B's ordering.

### The regression

`T(o) = T0(o) · Π_i φ_i(d_i)`, with `z_i = ln φ_i` at exponent 1, reusing the floor and ε of `_coordinate_phi` so there is one transform (10.e). Sum `z_i` within each of the six materials to `Z_m`, and fit `ln(T_actual/T0) = b + Σ_m k_m Z_m`, minimising the squared error plus `λ Σ_m (k_m - k)²`, where `k` is B's pooled exponent from `GradedEstimator`. Every `k_m ≥ 0`: solve the normal equations by Gaussian elimination, fix any negative exponent at zero and solve again until none is left (an active set). A shortfall never shortens a run. The new piece is `PhiFitter` in `infrastructure/gh/services/phi_fitter.py` with its interface and an in-memory fake; the capability `GradedEstimator` lacks is more than one explanatory variable.

### When the fit is trusted, and how N is recorded

All of these, each a `[estimate.phi]` key: at least `min_graded_runs` graded runs (proposed 30, a starting value and not a measurement: about four per fitted parameter); at least `min_varied` runs in which a material's `Z_m` differs from its most common value (proposed 8), else that material gets no exponent; and a leave-one-out error lower than that of φ ≡ 1. Every emission records `n`, the required N, both errors, `b`, `k`, each `k_m`, the constants, a φ version and a digest of the graded records used, in the forecast ledger's envelope (7.c). A prediction never grades a fit that used its own outcome.

### How T(o) and the repair ranking are emitted and shown

`T0` is the duration predicted before dilation; while unknown, `T(o)` is `null` and derivatives are reported per unit of `ln T`, which still ranks. For a measured coordinate above the floor, `∂ln T/∂d_i = k_m / (x_i - floor)`. Order: measured feasibility shortfalls first (10, 10.d), then the other measured coordinates below peak by magnitude, then unknown coordinates as "measure first", because an unknown has no derivative. `OperationEstimate.as_dict()` gains `duration.t_o_s`, and `repair` becomes `{ranking: [{coordinate, derivative, k, value}], measure_first: [...], n, required_n, phi_version}`; `lines()` prints the same order. `DeliveryEstimator._first_repairs` calls the same ranking service.

### No gradient yet

`repair.ranking` stays `null` with: `no gradient yet: <n> of <N> graded runs; phi is configured, not fitted`. This replaces `REPAIR_REASON`. The delivery forecast keeps its configured band, labelled as configured.

### What is built (#1561)

`PhiFitter`, `RepairRanker`, the `[estimate.phi]` keys, and the "no gradient yet" line with `n`
and N in both estimates. A graded run is one `estimate --record-run RUN --base-seconds S` kept,
and `grade-run --completed --seconds S` closed. `[estimate.phi] ridge` is the λ above (1.0, a
starting value). `T(o)` is not emitted: `T0` is not yet predicted by vibey-gh.

## Data this needs

| Field per graded run | Source | Exists today? | Produced by |
|---|---|---|---|
| Coordinate values and sources at prediction time | Forecast payload | Yes, when coordinates are supplied (`delivery_forecast.py:55-66`) | #134 probes |
| `T0` and its basis | Forecast | Not explicitly; only as days ÷ `phi_product` | A new field |
| Actual duration of the predicted work | Ledger event times | Not yet (`billing_ledger_reader.py:92` is a whole-ledger span) | #134 validation harness |
| Stage reached and whether the path completed | Run ledger | Not yet | #134 validation harness |
| Prediction id | Ledger envelope digest (`delivery_estimate_ledger.py:42-52`) | Yes | — |
| φ version | Forecast | Not yet | This design |
| Paid spend, for the cost side only | Billing export | Not used by this fit | #134 child 6 |

An exponent is identifiable only if its `Z_m` varies between runs. A material that is always at peak, or never measured, gets none. A historical delivery rate already contains the conditions of its time, so `T0` must be predicted from runs adjusted by the same φ, or the dilation is counted twice.

## Consequences

- Until the data exists the report changes only its wording.
- Six exponents cannot separate coordinates inside one material; within a material the order follows values.
- The delivery forecast and the operation estimate get one φ.

## Out of scope

The cost integral, the billing export, the validation harness, the probes and customer pricing.

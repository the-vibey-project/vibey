# 0137 — claudeloop-local is a paidloop adapter, declared-only

**Status:** proposed — needs operator ratification · **Date:** 2026-12-27 ·
**Cites:** sub-doctrines 8.b, 8.c, 12.e · **Related:** ADR-0015, ADR-0038, ADR-0064, ADR-0079, ADR-0107 ·
**Issues:** [#675](https://github.com/the-vibey-project/vibey/issues/675) ·
**Amends:** ADR-0107 §2 (claudeloop-local is no longer a local engine behind a switch) and ADR-0038 (it leaves the LOCAL tier)

## Context

`claudeloop-local` is the claudeloop binary run with a local backend profile. ADR-0038 placed it
in the LOCAL tier because its model runs on the operator's own hardware, and ADR-0107 §2 kept it
there as one of the opt-in local engines, each behind its own switch.

The operator ruled on 2026-09-22 that an adapter is sovereign only when both its tool and its
model are free. Claude Code is not FOSS, so the adapter is paid-side even when its model is local.
Sub-doctrines 8.b and 8.c were amended to say so and ratified by the merge of
[#2706](https://github.com/the-vibey-project/vibey/pull/2706): `claudeloop-local` is one of
`paidloop`'s adapters and is declared-only. This record brings ADR-0038, ADR-0107 and the code to
the canon.

## Decision

1. **Tier PAID.** The `claudeloop-local` descriptor is `EngineTier.PAID`, so it belongs to
   `paidloop` and never shares `sovereignloop`'s rotation. Every other field is unchanged: same
   binary, same profile, zero price per token.
2. **No feature switch.** `VIBEY_FEATURE_CLAUDELOOP_LOCAL` and `[features] claudeloop_local` no
   longer turn it on. The key still parses, so an older `vibey.toml` still loads, and whoever
   still sets either one is warned once that it is ignored (12.e).
3. **Declared-only.** It runs when the project's configuration names it: `[engines].enabled`, or
   the `engines` list of the VibeyProject resource. A declared `claudeloop-local` keeps its
   profile-built adapter and is preflighted on every selection, as before.
4. **It holds no local slot.** Hybrid dispatch (ADR-0079) counts and measures only LOCAL-tier
   engines, so `claudeloop-local` is weighed as a paid candidate there.
5. **ADR-0107 §2 now covers two engines.** The opt-in local engines behind their own switches are
   `gptossloop` and `qwenloop`. The rest of ADR-0107 stands.

## Consequences

- **A breaking change.** A project that relied on the switch must add `claudeloop-local` to
  `[engines].enabled`.
- **Less local verification.** With `gptossloop` as the only sovereign harness switched on, a
  review of its work goes to a paid-side engine.
- **The paid rules apply to it by tier.** Choosing it over a sovereign engine is recorded as a
  declared paid fallback, and in hybrid dispatch it counts toward the daily overflow cap, although
  its turns cost nothing.
- **`--engines` alone declares nothing.** The flag narrows a worker's engines; it adds none.

## Verification

- `tests/infrastructure/engines/test_claudeloop_local_paid.py` pins the tier, the declaration
  shapes, the ignored switch and its warning.
- `tests/application/test_engine_selector.py` pins that it no longer shares the sovereign tier.
- The `vibey loops` golden lists it under `paidloop`.

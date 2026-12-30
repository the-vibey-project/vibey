# 0143 — Claude first; a local engine only when named

**Status:** proposed — needs operator ratification · **Date:** 2026-12-29 ·
**Cites:** proposed amendment of sub-doctrines 8.a and 8.c; sub-doctrines 8.b, 10.f, 12.c ·
**Supersedes in part:** ADR-0038 (the local-first order) · **Related:** ADR-0070, ADR-0079,
ADR-0107, ADR-0137

## Context

ADR-0038 made any switched-on local engine outrank every paid one. ADR-0107 then made the
Claude Code CLI the engine surface's default, but left the selector local-first. So an operator
who switched a local model on for failover found every BUILD job given to a 14B model while
Claude was healthy, and was told nothing. In one delivery that produced a job marked succeeded
with no usable output.

## Decision

1. **The paid tier is chosen first**, in one worker (`TIER_PREFERENCE`) and across the two loops
   (`LOOP_PREFERENCE`).
2. **A switch makes a local engine available, not chosen.** It takes jobs only when `--engines`
   or `[engines].enabled` names it, or a declared failover (ADR-0070) confines a job to it.
3. **Hybrid dispatch (ADR-0079) is unchanged.** It declares local slots, so it keeps its
   local-first order. Declaring `[engines] mode = "hybrid"` names the switched-on local
   engines; the default, `auto`, names none.
4. **No usable engine is said, not waited out.** When every engine in the pool is out for a cause
   waiting cannot fix (not installed, not conformant, a failed login), the job parks at a
   `no_usable_engine` gate with each reason. An open circuit or a full capacity still defers.

## Consequences

- A setup that relied on a switch alone to build on a local model must now name it, for example
  `vibey worker --engines gptossloop`.
- Local-only delivery stays one flag away. Sovereign-first still holds on every other surface.
- A paid engine costs money. The budget brake and the caps are unchanged.

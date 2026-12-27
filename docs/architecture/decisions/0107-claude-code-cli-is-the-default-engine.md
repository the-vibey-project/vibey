# 0107 — The Claude Code CLI is the default engine; local engines are opt-in and gptossloop is the failover

**Status:** proposed · **Date:** 2026-12-18 · **Cites:** SD-01 v1.0 §6; sub-doctrines 8.a, 8.b, 8.c, 12.c, 12.d · **Related:** ADR-0005, ADR-0027, ADR-0038, ADR-0042, ADR-0064, ADR-0099, ADR-0103 · **Amends:** sub-doctrine 8.a (its "always and forever" sovereign-first rule, for the engine surface) and sub-doctrine 8.b (the engine surface's default); ADR-0064 (`gptossloop` is no longer on by default) · **Amended by:** ADR-0137 (§2: `claudeloop-local` is paid-side and declared-only)

**Owes:** the advertised ADR count in `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `README.md` and `docs/index.md` (`tests/meta/test_adr_counts.py`), a nav entry in `properdocs.yml`, a fragment in `changelog.d/`, and a regenerated corpus index. All are in the change that carries this record.

## Context

ADR-0064 made `gptossloop` the sovereign engine and switched it on by default, and sub-doctrine 8.a made the sovereign path the first choice "always and forever". Together they made the local GPT-OSS engine the one every run used unless someone switched it off, and they made the paid Claude Code CLI a fallback.

On 2026-12-18 the operator directed the reverse for the engine surface: the Claude Code CLI is the default, and `gptossloop` stays as the sovereign failover. This record amends the canon to say so. It does not change any other surface's sovereign default.

## Decision

1. **The engine surface's default is `paidloop`, through `claudeloop`.** `DEFAULT_ENGINES = ("claudeloop",)` and `DEFAULT_LOOP = Loop.PAID`.
2. **Local engines are opt-in, each behind its own switch.** `gptossloop` (`VIBEY_FEATURE_GPTOSSLOOP=1` or `[features] gptossloop = true`), `qwenloop` and `claudeloop-local` are off by default. `LOCAL_ENGINES_ON_BY_DEFAULT` is empty; the mechanism stays, so a future engine can ship on by a later record.
3. **`gptossloop` is the sovereign failover.** `[failover] target_engine` keeps its default, `gptossloop` (`DEFAULT_TARGET_ENGINE`).
4. **With no `--provider`, DESIGN and DECOMPOSE run on `claudeloop`.** `--provider gptossloop` still selects the sovereign providers.
5. **Sub-doctrine 8.a is amended.** Sovereign-first holds on every surface the operator has not declared otherwise. The engine surface's declared default is the Claude Code CLI, and that declaration governs it.

## Consequences

- **Default runs spend paid credits.** On a fresh install, DESIGN and DECOMPOSE call the paid CLI. The budget-cap rule (8.b, Constitution III.2) governs that spend; this record does not change any cap.
- **A switched-on local engine is still preferred by the selector.** Turning `gptossloop` on sends BUILD work to it first (8.a within the LOCAL tier, ADR-0038). This record leaves that rule as it is. Whether an opted-in local engine should still outrank the paid default is an open question for the operator.
- **Failover to a switched-off `gptossloop` does not happen (resolved 2026-12-18).** The service resolves `[failover] target_engine` by name only, so the wiring checks the pool: a worker fails a project over only when `[failover] enabled` and the target is switched on in its pool. With `gptossloop` off, the default, a paid capacity rejection records no failover and starts no runner nobody enabled (12.d); rotation continues as before and the worker logs why (ADR-0070).
- **Alternatives.** Keeping sovereign-first with paid as an opt-in was the prior default, and the operator's direction replaces it. Making paid the default and deleting the local engines was rejected: they remain the failover and the opt-in.

## Verification

- The code change (`feat/default-engine-claudeloop`) pins the default in `tests/domain/test_config.py`, `tests/application/test_loops.py`, `tests/cli/test_loops_cli.py` and the loops golden.
- `tests/meta/test_agent_instructions.py` checks `CLAUDE.md`, `AGENTS.md` and `GEMINI.md` against `docs/agents/instructions.toml`.
- This record is a draft until the operator's merge ratifies it (Article II.3). No agent merges it.

# 0116 — One gate set for one tree

**Status:** accepted · **Date:** 2026-12-20

**Canon:** sub-doctrine 9.g (amended) and 9.h (amended). It is law from the operator's ratifying merge of the change that carries it (ADR-0020).

**Supersedes:** ADR-0022 (an absorbed package keeps every gate it arrived with). **Amends:** ADR-0023 (four layers, four floors).

## Context

ADR-0022 rejected folding the tenants into the root run because that would be "three silent lowerings in one move": a tenant's floor, linters and interpreters would stop being asserted. The rule it protected is right and stays. What changes is that there are no longer tenants (ADR-0115): their code is `vibey/<layer>/<context>`, and gates that run per tenant directory have nothing to run on.

## Decision

1. **Every test lives in `tests/`**, mirroring `src/vibey` one to one: `src/vibey/domain/gh/services/forge_selector.py` is tested by `tests/domain/gh/services/test_forge_selector.py`. Meta, system, live and contract suites keep their directories; shared fixtures and doubles live in `tests/support/` and `tests/fakes/`. No test, fixture or conftest lives under `src/`.
2. **Every layer carries the floor, at 100% of branches, gated separately:** `domain`, `application`, `infrastructure`, `cli`, and — new — `capabilities`, `jsonrpc`, `mcp` and `bootstrap`. `tui` remains the single written exemption, with the reason it had in ADR-0023.
3. **A floor is not weakened by the merge.** A context whose floor measured lines (`bootstrap`, 100% line) is gated on branches: stricter, so allowed. No floor is lowered; none is exempted.
4. **No interpreter is dropped.** Every context ran on 3.12, 3.13 and 3.14 (the `tools` matrix). The root `gates` job gains that matrix; the `tools` and `tools-lint` jobs end because nothing remains for them to do.
5. **One set of linters.** `ruff`, `ruff format`, `mypy --strict` and `lint-imports` cover everything under `src/vibey`. The `vibey_gh` black/isort pair retires with the tenant: the tree has one formatter.
6. **The shape is gated** (ADR-0117, ADR-0118): `tests/meta/test_source_shape.py` and `tests/meta/test_src_holds_only_code.py`.
7. **Tests that pinned the tenant layout** are rewritten against the new tree or retired, each with its reason recorded in the commit that retires it: `test_tools_matrix_covers_every_package`, `test_tenant_mypy_is_strict`, `test_pre_1_0_versions` (one version), `test_ci_tiers_keep_every_row` and its snapshot, and the path assertions in `test_every_python_file_is_gated`, `test_every_test_file_is_collected`, `test_shipped_trees_are_reachable`, `test_sdist_contents`, `test_container_context`. The interface and facade convention tests of the old layout are retired because the shape gate enforces the same rules, uniformly, for the whole tree: `tests/application/test_interfaces_convention.py` and its `claudeloop` and `codexloop` twins (interfaces live in `interfaces/` beside each code folder, ADR-0117), `tests/infrastructure/bootstrap/test_abstract_interfaces.py` (the bootstrap context's hand-written ABC interfaces are Protocols now) and `tests/infrastructure/bootstrap/composition_roots/test_package_facades.py` (the thin `vibey.bootstrap.*` package facades are gone: every `__init__.py` is empty).

## Consequences

- The measured baseline of every context's branch coverage is taken before the move and recorded in the change; the merge does not happen until every layer reads 100%. A shortfall is closed with tests, never by lowering a floor (9.h).
- `.github/ci-areas.toml`, `.github/ci-matrices.toml`, `scripts/prepush_tier.py`, `vibey-gh cover-changed` and `vibey-gh test-impact` key on the new paths. Required check names are unchanged, so the ruleset keeps binding.

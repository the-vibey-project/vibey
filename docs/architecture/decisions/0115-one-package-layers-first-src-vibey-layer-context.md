# 0115 — One package, layers first: `src/vibey/<layer>/<context>`

**Status:** accepted · **Date:** 2026-12-20

**Canon:** sub-doctrine 9.j — *one tree, one package* (new), and the amendment of 9.g. It is law from the operator's ratifying merge of the change that carries it (ADR-0020).

**Supersedes:** ADR-0021 (the absorbed subtrees and the uv workspace), ADR-0037 §3 ("the workspace is unchanged — every tenant keeps its own `pyproject.toml`"), and ADR-0069's "the importable packages and the console scripts are unchanged" for the *importable packages* only. The console scripts are unchanged. ADR-0017's phrase "family package" now means a context inside `vibey`.

## Context

Measured on `b64830802` (develop, 2026-12-20): eight importable packages (`vibey`, `claudeloop`, `codexloop`, `qwenloop`, `vibey_runners.common`, `vibey_gh`, `vibey_bootstrap`, `vibey_skills`) under three roots, seven tenant `pyproject.toml` files and a uv workspace, shipped as one wheel (ADR-0037, ADR-0069). The tenants keep their own tests, their own meta files (5 `CLAUDE.md`, 5 `CHANGELOG.md`, 7 `LICENSE`), their own agent directories (22 dot-directories under `src/`) and their own gates.

Merging the trees by simple concatenation collides on 82 relative paths — `domain/plan.py` exists in `vibey`, `claudeloop` and `codexloop`; `cli/app.py` in all three runners — and would make `domain`, `cli` and `infrastructure` top-level import names, which shadow any other package of the same name on the install host.

The separation bought independence that no longer exists: one version (`0.4.0` everywhere), one wheel, one release, one CI. What remains of it is cost — each tenant is gated differently (ADR-0022), tested from its own directory, and configured twice.

## Decision

**There is one importable package, `vibey`, in `src/vibey/`, and one `pyproject.toml`.** Its second path segment is the **layer**, its third the **context**:

```
src/vibey/<layer>/<context>/<folder>/<module>.py
```

- **Layers** (closed list): `domain`, `application`, `infrastructure`, `cli`, `tui`, `capabilities`, `jsonrpc`, `mcp`, and `bootstrap` (the composition roots). The onion order is unchanged: `cli > tui > infrastructure > application > domain`; `capabilities`, `jsonrpc` and `mcp` sit beside `application` and may import `domain` only; `bootstrap` imports every layer and is imported by none.
- **Contexts** (closed list, declared in `pyproject.toml` under `[tool.vibey.layout]`): `engine` (the former `vibey` core), `claudeloop`, `codexloop`, `qwenloop` (both `qwenloop` and `gptossloop`), `runners` (the former `vibey_runners.common`), `gh`, `bootstrap`, `skills`. A new context is a change to that table, and to nothing else.
- **Contexts are independent, along declared edges.** A context imports another only where `[tool.vibey.layout.context_imports]` lists the edge (measured from the code: `engine` → `runners`, `skills`, `gh`, `bootstrap`; `claudeloop`, `codexloop`, `qwenloop` and `gh` → `runners`; `bootstrap` → `gh`). Along a declared edge a context may import anything of the other's, because the family dogfoods itself (CLAUDE.md, "Dogfood the family"; ADR-0017): the engine uses `vibey-gh`'s Sabbath window rather than keeping a second one. What is forbidden is an *undeclared* edge: the three runners cannot reach into one another, and `runners` imports no other context. A context with no edge imports nothing of another's. `.importlinter` enforces it, and its contracts are generated from the tree and the table, not listed by hand (ADR-0044's hand-listed interface packages end).
- **The workspace ends.** `[tool.uv.workspace]` and the seven tenant `pyproject.toml` files are deleted; their dependencies move to the root file's optional-dependency groups, so `domain` stays dependency-free. The ten console scripts keep their names and gain new targets (ADR-0116 says how a target is written).
- **One version.** `test_pre_1_0_versions` asserts the single version.
- **Nothing the old import names reached keeps working.** There is no compatibility shim: the old names are removed, and the release says so. Everything the project itself ships that called `python -m vibey_gh…` calls the console script instead (`vibey-gh …`), so the next move cannot break an adopter again.

## Rationale

**Layers first** because the layer is the rule that is enforced (purity, dependency direction, coverage floor); the context is a grouping. A reader who knows the onion finds every `domain` module under `domain/`, and the four floors of ADR-0023 become `--include='src/vibey/<layer>/*'` with no list of packages to maintain.

**One package** because the collisions have no honest resolution inside separate top-level names, and because the isolation they offered was already conceded in ADR-0037.

## Consequences

- A one-time, breaking import change. It ships in a minor release under `[version] max_major = 0` as `refactor!:`.
- ADR-0021, ADR-0037 §3 and the quoted clause of ADR-0069 are marked *superseded by ADR-0115*. ADR-0017's phrase is read as above.
- The vibey-gh canon moves from `docs/gh/` to `docs/governance/` (ADR-0119). `.vibey-gh.toml` `self_source`, `content_paths` and the per-tenant prefixes are rewritten; ADR-0034's marketplace sources re-root.
- No more than one release carries the change; it is not split across versions.

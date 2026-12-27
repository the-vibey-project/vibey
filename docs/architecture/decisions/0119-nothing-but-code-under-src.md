# 0119 — Nothing but code under `src/`

**Status:** accepted · **Date:** 2026-12-20

**Canon:** sub-doctrine 9.l — *src holds the code, the root holds everything else* (new). It is law from the operator's ratifying merge of the change that carries it (ADR-0020).

## Context

Each absorbed tenant arrived as a whole repository: 536 test files in seven `test/` and `tests/` directories, 5 `CLAUDE.md`, 5 `AGENTS.md`, 4 `GEMINI.md`, 5 `CHANGELOG.md`, 7 `LICENSE`, 3 `NOTICE.md`, 6 `SECURITY.md`, and 22 agent and tool dot-directories (`.claude`, `.cursor`, `.agent`, `.agents`, `.vscode`, `.github`, `.githooks`, `.claude-plugin`) — each a second source of guidance that sub-doctrine 9.i says must not exist.

## Decision

`src/vibey/` holds Python modules (`*.py`), `py.typed`, and package data declared in `pyproject.toml` (templates and data files the wheel ships). Everything else lives at the repository root, once:

- **Tests** — `tests/`, mirroring `src/vibey` (ADR-0116).
- **Scripts and tools** — `scripts/`, grouped by context (`scripts/<context>/`); each script is a class behind an interface (ADR-0117).
- **Documentation** — `docs/`; a context's docs under `docs/<context>/`, the governance canon under `docs/governance/`, a context's historic ADRs under `docs/architecture/decisions/<context>/` unrenumbered.
- **Meta** — one `LICENSE` (carrying every copyright holder the merged licences named), one `NOTICE.md`, one each of `CHANGELOG.md`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`. A context's historical changelog moves to `docs/history/<context>-changelog.md`.
- **Agent guidance** — `.claude`, `.cursor`, `.agents`, `.agent` and the generated `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, at the root only, from the one source of 9.i.
- **Plugins, examples, deploy, design, clients, packaging, research** — root directories of those names.
- **Tooling configuration** — one root `.pre-commit-config.yaml`, `.editorconfig`, `.gitattributes`, `.gitignore`.

## Consequences

- `tests/meta/test_src_holds_only_code.py` fails the build on any other file under `src/`.
- `.vibey-gh.toml` `content_paths`, `self_source` and the per-tenant prefixes, the wheel's `packages` and `sources`, and the Dockerfile's `COPY` lines name `src/vibey` alone.
- The tenant ADR series (claudeloop 7, qwenloop 3, vibey-gh) are kept as historical records and are not renumbered or rewritten.

# 0118 — The folder vocabulary

**Status:** accepted · **Date:** 2026-12-20

**Canon:** sub-doctrine 9.k — *a folder names what is in it* (new). It is law from the operator's ratifying merge of the change that carries it (ADR-0020).

## Context

ADR-0115 fixes `src/vibey/<layer>/<context>/`. Below the context, the current tree has 67 free-form entries in `infrastructure/` alone (`acp`, `aws`, `blob`, `build`, `bus`, `cache` … plus loose modules such as `sabbath.py` and `supervisor.py`), and the bootstrap tenant has 46 façade `__init__.py`. Without a closed vocabulary, "where does this class go?" has as many answers as authors.

## Decision

Below `<layer>/<context>/` there are only these folders, and every `.py` file sits in one of them. The list is closed; a seventh name is a new ADR.

| folder | holds | kind |
|---|---|---|
| `models/` | value objects, entities, enums, exceptions | shell |
| `contracts/` | DTOs, wire and message schemas that cross a boundary (hub API, JSON-RPC, MCP, ACP, queue messages, config documents) | shell |
| `services/` | behaviour: policies, codecs, selectors, use cases, renderers | behaving |
| `repositories/` | reads and writes of state: database, filesystem, ledger, cache, blob | behaving |
| `controllers/` | entry points: CLI commands, TUI screens, HTTP handlers, ACP and MCP servers, worker mains | behaving |
| `interfaces/` | the `Protocol` of every class in the sibling folder, mirrored name for name | contract of the above |

- Every folder that holds code carries its own `interfaces/` (ADR-0016's mirror, ADR-0117). `models/` and `contracts/` need none: shells have no behaviour to declare.
- A sub-area inside a context (for example `forge` in `gh`) is a prefix on the file name or a nested context folder, never a seventh vocabulary word: `services/forge_github_adapter.py`.
- `__init__.py` is empty (ADR-0117) and `py.typed` is the only non-code file; `src/` holds nothing else but declared package data (ADR-0119).
- `bootstrap/` holds composition roots, one class per root, under `controllers/`-style naming: `vibey/bootstrap/<context>/controllers/<context>_composition_root.py`.

## Consequences

- `tests/meta/test_source_shape.py` rejects a file outside the vocabulary, a class in the wrong folder for its kind (a behaving class in `models/`, a shell in `services/`), and an `interfaces/` folder with an unmirrored file.
- `.importlinter` contracts are generated from this table and checked in CI; `models` and `contracts` import `models`, `contracts` and the standard library only; `controllers` may import `services`, `repositories`, `contracts` and `models`, and a controller may compose the controllers of its own context, so no independence rule holds between them (the generated contracts record none).

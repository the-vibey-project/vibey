---
name: codexloop-architecture
description: Onion layers for the codexloop context (domain, application, infrastructure, cli, bootstrap), import-linter, and where new code belongs. Use before adding a module for codexloop under src/vibey/.
allowed-tools: Read Grep Glob Bash(lint-imports)
---

# codexloop architecture

Dependencies point inward. `import-linter` enforces this in CI. codexloop is the `codexloop`
context of the one `vibey` package: it has no tree of its own, only a folder per layer
(ADR-0115).

```
src/vibey/
├── domain/codexloop/          # PURE. stdlib + vibey.domain only. No I/O, no async.
├── application/codexloop/     # Protocol ports + use cases. Imports domain + stdlib.
├── infrastructure/codexloop/  # Adapters. ONLY layer that may import openai.
├── cli/codexloop/             # Typer. Calls application via bootstrap.
└── bootstrap/codexloop/       # Composition root -- the ONE layer that sees every other.
```

Inside each layer folder the vocabulary is closed: `models/` and `contracts/` (shells),
`services/`, `repositories/` and `controllers/` (behaviour), and an `interfaces/` folder
beside each (ADR-0118). One class per file, each behaving class behind its interface
(ADR-0117; `python scripts/source_shape.py` reports every violation).

## Where does new code go?

1. Touches FS, network, clock, or an SDK? -> `infrastructure/codexloop/`, behind a
   `Protocol` in a `services/interfaces/` folder of `application/codexloop/`. Never
   `import openai` elsewhere.
2. Pure decision, zero I/O? -> `domain/codexloop/`. Examples: `classify`,
   `waiting`, `completion`, `capacity`.
3. Orchestration (port -> domain -> port)? -> `application/codexloop/`.
4. Argument parsing / terminal formatting? -> `cli/codexloop/controllers/`.
5. Wiring an adapter to a port? -> `bootstrap/codexloop/` only.

When in doubt, push logic inward. `lint-imports` names the broken contract; the contracts are
generated from `[tool.vibey.layout]` in `pyproject.toml` (`python scripts/importlinter_contracts.py
check`). See ADR 0001 and ADR-0115.

---
name: vibey-clients
description: The vibey-engine clients for TypeScript, Rust, C and C++ under clients/ — what they may hold, how to follow a hub API change through all of them, how to test each, and how they are released. Read before changing clients/, or the hub's API or scopes.
allowed-tools: Read Edit Write Bash
---

# vibey clients

Four languages, three packages, one rule: **no vibey logic outside Python** (ADR-0142, sub-doctrine 9.e).
A client finds or installs the engine, finds the hub, and calls `/api/v1`. If a change needs a decision
about projects, gates or money, make it in the hub and let the clients call it.

| Directory | Ships as | Made of |
|---|---|---|
| `clients/typescript` | npm `vibey-engine`: the `vibey` command and a library, no runtime dependencies | Its own code |
| `clients/rust` | crates.io `vibey-engine`: the same two (`cli` feature, on by default) | Its own code |
| `clients/c` | Release archives, a vcpkg port and a Conan recipe | The Rust crate, behind `vibey.h` and `vibey.hpp` |
| `clients/shared` | Nothing: the pinned uv release and the cases every client must pass | |

## Rules that are easy to break

- **The agent token only.** Never read the host token. A gate that spends raises `SpendNeedsHost`
  (`VIBEY_ERROR_SPEND_NEEDS_HOST` in C) with the `vibey answer` command in it.
- **The token never appears** in an error, a log or a URL.
- **Loopback only**, no redirects, no proxy.
- **One send per write.** Only reads, and a gate answer under one request id, may be retried.
- **Ask before installing.** With no terminal, install only when `VIBEY_ENGINE_INSTALL=yes`, else exit 78.
  No npm `postinstall`, and no network in `build.rs`.
- **Generated files are never edited**: `src/generated/` in both packages, and `vibey.h`.
- TypeScript, never JavaScript (9.f). One class per file, behind its interface (9.b).

## When the hub's API changes

1. Change the hub, then `uv run vibey serve --openapi > docs/reference/hub-api.json`.
2. Regenerate the types:

   ```bash
   npm ci --prefix clients/typescript/generator && npm --prefix clients/typescript run generate
   cargo run --manifest-path clients/rust/generator/Cargo.toml
   ```

3. For a new operation, add it in both `clients/typescript/src/hub/` and `clients/rust/src/hub/operation.rs`,
   with a method, or add it to the declared exclusions with a reason. `contract.test.ts` and `contract.rs`
   fail until one of the two is true.
4. C needs no new function: `vibey_call` takes any covered operation by its id. After a change in
   `clients/c/src`, run `cargo run --manifest-path clients/c/generator/Cargo.toml`.
5. A rule both languages must follow goes in `clients/shared/cases/*.json`, never in one test suite.
   `spending-gates.json` is also read by `tests/domain/test_hub_scope.py`, so it cannot drift from the
   hub's own rule.
6. Update the guides: `docs/guides/use-from-typescript.md`, `use-from-rust.md`, `use-from-c-and-cpp.md`.

## Test each one

```bash
(cd clients/typescript && npm ci && npm test && npm --prefix generator ci && npm run check --prefix generator)
(cd clients/rust && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
(cd clients/c && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
```

`cargo test` compiles the Rust README's examples. The examples in the guides are **not** tested: when you
change one, run it. CI adds a clean machine with no Python or uv for the first two, and installs the C
archive through CMake, Conan and vcpkg (`client-c`).

## Release

All of them carry the engine's version; `[version] files` in `.vibey-gh.toml` lists the manifests and
lockfiles, and `vibey-gh` writes them. Never set one by hand.

- `npm` and `crates-io` in `vibey-engine.yml` run on `main` after PyPI, and do nothing until their channel is
  `enabled` in `packaging/channels.toml`.
- **The operator publishes the first version of each by hand**, registers the workflow as the trusted
  publisher, and only then enables the channel. An agent does none of these: a crates.io version can never
  be replaced.
- The C archives and recipes come from `scripts/c_client_package.py`, through `release-binaries.yml`.

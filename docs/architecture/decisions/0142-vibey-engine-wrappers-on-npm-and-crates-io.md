# 0142 — `vibey-engine` wrappers on npm and crates.io

**Status:** proposed — needs operator ratification · **Date:** 2026-12-28 ·
**Cites:** proposed amendment of sub-doctrine 9.e; sub-doctrines 2.b, 7.b, 9.f, 10.f, 12.c ·
**Supersedes in part:** ADR-0019 (its npm wrapper row) · **Related:** ADR-0028, ADR-0068, ADR-0069,
ADR-0108 · **Issues:** [#2016](https://github.com/the-vibey-project/vibey/issues/2016),
[#2017](https://github.com/the-vibey-project/vibey/issues/2017)

## Context

vibey is installed and used through Python. A JavaScript, TypeScript, Rust, C or C++ developer has no
package in their own registry and no library in their own language. Rewriting the engine twice is
not on the table. The hub (ADR-0068) already serves a committed OpenAPI 3.1 contract that any
language can call.

Sub-doctrine 9.e says only one package is published, so publishing anywhere else needs the canon
amended first. The operator decided the shape, the engine delivery, the name and the reach on
2026-12-28. On that day `vibey-engine` was unused on npm and on crates.io, and `vibey` on npm
belonged to someone else. The operator added C and C++ the same day, delivered by GitHub release,
vcpkg and Conan.

## Decision

1. **Two wrappers, both named `vibey-engine`:** one on npm, one on crates.io. Each holds a command
   (`vibey`) and a typed client library.
2. **A wrapper holds no engine logic.** The command finds or installs the Python engine and hands
   over to it. The library finds the hub and calls `/api/v1` with the agent token, so it can do no
   more than the agent principal can, and it never answers a spending gate.
3. **The engine arrives through uv, on first use, after asking.** It is the pinned
   `vibey-engine[hub]` release from PyPI. Nothing is downloaded by an install script or a Rust
   `build.rs`. A downloaded uv is one pinned version, checked against a SHA-256 the wrapper ships.
4. **One version.** A wrapper carries the engine's version and is published from `main` only, after
   the engine it names, by trusted publishing from `vibey-engine.yml`. The first version on each
   registry is published by hand, because the registry requires a package to exist before a trusted
   publisher can be registered (crates.io; npm's documentation does not say, so the same is
   assumed). `develop` builds the packages and publishes neither: a crates.io version can never be
   overwritten.
5. **Server side only.** The npm package runs in Node, Bun, server code and Electron's main
   process. The hub's refusal of cross-origin browser requests is unchanged.
6. **Sources live under `clients/`** (ADR-0119). The TypeScript wrapper is TypeScript only (9.f).
   Each README says what is not included (PostgreSQL, the engine CLIs) and links the governance
   (2.b, 7.b).
7. **C and C++ reuse the Rust wrapper.** `clients/c/` is a C99 interface over the crate and a C++17
   header over that, so the rules on tokens, loopback and spending gates have no third copy. It is a
   library only. C and C++ have no one registry, so compiled archives for macOS and Linux go on the
   GitHub release, beside a vcpkg port and a Conan recipe that name them by checksum.

This does not bring back an app (ADR-0108): a wrapper is a package a developer builds with, not a
surface vibey keeps for a person.

## Consequences

Frontend and desktop developers can run vibey and build on it without writing Python. They still
need PostgreSQL 14+ and an engine CLI, and Windows stays unsupported outside WSL.

The project takes on two more registries, two more toolchains in CI and a release step that can
fail after PyPI has already published. Publishing to npm and crates.io is not reversible: a version
can be yanked or deprecated, not replaced. A ratified canon change yanks prior releases, so later
amendments reach these registries as `cargo yank` and `npm deprecate`.

The vcpkg and Conan recipes work from the release as they are. Listing them in the registries most
people search is not ours to decide: vcpkg's guide discourages ports that install compiled files, and
ConanCenter's says recipes should in general build from source. The operator submits them, or not.

Not built by this record: the wrappers, the hub changes they need (`vibey hub status --json` and
stable operation names), the publishing jobs and the channel entries. Neither name is reserved
until its first version is published.

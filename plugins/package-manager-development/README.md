# Package Manager Development

Helps you build or reason about package managers and the registries they download from. It covers each part: manifest, resolver, lockfile, fetcher, linker and cache.

**Use it when** you are designing dependency resolution, lockfiles, publishing or supply-chain defences. It is a deep technical reference, not a course.

```text
/plugin install package-manager-development@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **package-manager-versioning-and-resolution** (§0–§4): version schemes and constraints, the manifest, dependency resolution algorithms, and lockfile design and reproducibility.
- **package-manager-registries-and-installation** (§5–§7): registry design and APIs, the cache, installation layout and linking, and publishing and authentication.
- **package-manager-supply-chain-and-workspaces** (§8–§10): supply-chain attacks and defences, lifecycle scripts and building, and workspaces, monorepos and overrides.
- **package-manager-ux-ecosystems-and-governance** (§11–§14): performance, user experience, governance and sustainability, and deprecation and yanking. It compares npm, pip/uv, Cargo, Go modules, Maven, NuGet, apt/dnf, Nix and others.
- **package-manager-reference** (§15–§20): anti-patterns, contested questions, a currency snapshot, the core reading, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 5 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.

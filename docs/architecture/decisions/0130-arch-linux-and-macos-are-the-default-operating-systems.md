# 0130 — Arch Linux and macOS are the default operating systems, and every change is proven on both

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 8.h, 8.a, 8.b · **Related:** ADR-0019, ADR-0022, ADR-0023, ADR-0095 ·
**Issue:** [#526](https://github.com/the-vibey-project/vibey/issues/526) · **Evidence:** `develop` at `dea036e7d`; the CI half of this decision is filed and unbuilt

**Owes:** nothing new as conduct. The rule is 8.h, which is ratified (`docs/governance/doctrines.md:412`); this record is its mechanism (ADR-0020).

## Context

8.h: "a change that works on one but not the other is not done."

In `.github/workflows/ci.yml` every job runs on an Ubuntu runner; none runs on Arch Linux or macOS. The README says macOS or Linux, and Windows is not supported. `vibey install` takes `--postgres`, `--database` and `--model`, and its host recipes include pacman and Homebrew.

## Decision

1. Arch Linux is the default sovereign operating system and macOS the default paid one. The sovereign one comes first (8.a); both have the same standing.
2. Every change is proven on both. This is owed: the gate sweep on Arch Linux ([#500](https://github.com/the-vibey-project/vibey/issues/500)) and on macOS ([#502](https://github.com/the-vibey-project/vibey/issues/502)), and both as required checks ([#503](https://github.com/the-vibey-project/vibey/issues/503)). All open.
3. The installer serves both. Smoke tests of `vibey install --check` and `vibey doctor` on both are [#501](https://github.com/the-vibey-project/vibey/issues/501), open.
4. An OCI image is not exempt from 8.h (the operator's ruling of 2026-10-24, recorded in ADR-0019). The runnable image gains an Arch Linux variant ([#614](https://github.com/the-vibey-project/vibey/issues/614)), published beside the Debian one ([#698](https://github.com/the-vibey-project/vibey/issues/698)). Both open.
5. Executables are built per operating system, on Arch Linux and on macOS (ADR-0019).
6. Other operating systems are supported where they can be, never at the expense of these two.

## Consequences

- Once the gates exist, every change waits on them on both systems.
- Until then, 8.h is a rule the pipeline does not enforce: a change can merge without having run on either default system.

## Alternatives rejected

- **Ubuntu as the sovereign default:** 8.h names Arch Linux. Ubuntu runners are what CI uses today, not the default.
- **Proving on Linux and trusting macOS:** 8.h gives them the same standing.

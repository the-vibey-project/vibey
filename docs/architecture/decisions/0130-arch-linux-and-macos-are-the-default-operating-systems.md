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

## Amendment 2026-12-26 — the gates run on Arch Linux, with a PostgreSQL

**Context.** The specs for [#500](https://github.com/the-vibey-project/vibey/issues/500) and
[#502](https://github.com/the-vibey-project/vibey/issues/502) asked for one job with no services,
holding a byte-for-byte copy of the `gates` steps. Since they were written the suite runs in
shards and `gates` only combines their coverage, and the database tests are what carry several
floors.

**Ruling.** The operator decided in chat on 2026-12-26 that each sweep may have a PostgreSQL: a
service container on Arch Linux, Homebrew's `postgresql@17` on macOS.

**Mechanism, for Arch Linux.** `tests-arch` runs the suite in the same shards as `tests`, and
`gates-arch`, published as `gates (Arch Linux)`, runs the static gates of `lint`, combines the
shards' coverage and runs the floors, bandit and pip-audit. "The same as `gates`" means the same
`run` text for every gate and for the suite, held by `tests/meta/test_ci_default_os.py`. Neither
job narrows with the diff. A pull request into a feature branch does not run them (ADR-0120). The
container's kernel is the Ubuntu host's, so this proves the Arch userland, and the steps run as an
unprivileged user. There is no RabbitMQ: the ruling names PostgreSQL only.

This amends the "owed" in decision 2 for Arch Linux. macOS
([#502](https://github.com/the-vibey-project/vibey/issues/502)) is below; the required checks
([#503](https://github.com/the-vibey-project/vibey/issues/503)) follow in their own change.

**Mechanism, for macOS** ([#502](https://github.com/the-vibey-project/vibey/issues/502), the same
day, under the same ruling). `tests-macos` and `gates-macos`, published as `gates (macOS)`, hold
what the Arch pair holds, on `macos-latest`. A hosted macOS runner has no service containers, so
the suite's server is Homebrew's `postgresql@17`, started in the job with scram-sha-256 sign-in.
Hosted macOS runners run at most five jobs at once on the current plan, so these queue behind each
other and behind the other macOS jobs.

**The required checks** ([#503](https://github.com/the-vibey-project/vibey/issues/503)).
`gates (Arch Linux)` and `gates (macOS)` are declared required on develop and main, beside what
was already required (`.vibey-gh.toml`). The ruleset is applied only once both jobs are on develop
and have run green there.


# 0145 — A project may start in BUILD

**Status:** proposed — needs operator ratification · **Date:** 2026-12-31 ·
**Cites:** sub-doctrines 9.c, 10.f · **Related:** ADR-0016, ADR-0092, ADR-0144 · **Amends:** ADR-0108

## Context

Every project went through DESIGN: an interview, research and a written spec. `vibey new
--accept-spec-json` skipped it, but wanted a full spec as JSON, and a model still split that
spec into work items before any code was written. For a small job, or one already planned
elsewhere, both steps cost time and money and add nothing.

## Decision

1. **`vibey new --build` and `--plan` start a project in BUILD.** `--build` takes a task in
   words (`--intake`, `--intake-file` or a spec file) and builds it as one item. `--plan` takes
   the person's own work items.
2. **No new way into BUILD.** vibey writes the smallest spec that says what was asked, and the
   project passes DESIGN's acceptance guard with it. The ledger names `new-direct-build`.
3. **No planner is asked.** The `build.decompose` job carries the request, and every plan rule
   still judges the items.
4. **Every item still has a check.** The first that applies: `--check`, the `[gates]` test
   commands, one found in the repository, or `scripts/vibey-check.sh`, which the work writes.
   Unless the person gave the check, the session is told to add a test that fails without its
   change.
5. **The reviewer is told the task.** `build.verify` sends the objective and criteria in words,
   not only their ids, and tells the reviewer to distrust a check vibey chose.
6. **The request survives a new cycle.** A REVIEW loop-back and `config refresh --replan` carry
   it to the next cycle's plan, with what REVIEW found.

7. **A project in DESIGN may skip the rest of it.** `vibey design skip` builds the intake and
   the answers already given, or the person's plan, through the same guard.
8. **Editors and AI tools may do both, without a confirmation turn**, under the `run` scope,
   through the hub running the same commands: `build`, `check` and `plan` on a project start,
   `POST /projects/{id}/build`, `vibey_skip_design` and `/build`. This amends ADR-0108, whose
   chat starts needed no confirmation because DESIGN asked first. The tools say to skip only
   when the person asks, and plain words in chat never skip.

## Consequences

- A check or a plan names commands that run on the host exactly as written, with no model in
  between to refuse one. The hub therefore refuses both unless the host sets
  `[hub] device_commands = true`, which is off by default. Building and skipping DESIGN need no
  such setting: vibey chooses the check.
- A model that misreads a person can start paid work with no question asked. A hub-started
  project has a spending cap only when `vibey.toml` sets one.

- Nothing asks a question before paid work starts. The spending cap limits it only when one is
  set.
- A check the work writes itself is weaker than a person's: the same engine writes the code and
  the test. The reviewer is the independent judgement, and with one engine it reviews its own
  work.
- One item is one session. A task over 12,000 characters is refused, because the brief would be
  cut.
- A plan is refused, naming what is wrong, before a project exists.

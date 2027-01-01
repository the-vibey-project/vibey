---
description: A project over code that already exists can start at REVIEW or deployment, and a finished one can be deployed later.
---

# 0146 — Existing code may start at REVIEW or at deployment

**Status:** proposed — needs operator ratification · **Date:** 2026-12-31 ·
**Related:** ADR-0014, ADR-0145

## Context

Every project started at DESIGN or, since ADR-0145, at BUILD. Code that was already written
had no way to be reviewed or deployed without being designed and built again. A project that
finished without deploying, including one set to `[deploy] skip`, could not be deployed later:
the phase model allowed `done → deploy`, but nothing performed it.

## Decision

1. **`vibey new --review` starts existing code at REVIEW.** The person says what the code is
   for, and vibey writes the smallest spec that records it, as ADR-0145 does. From there the
   ordinary REVIEW routing applies: accepting finishes the project, requested changes go to
   DESIGN or BUILD, and a failing check goes to BUILD.
2. **`vibey new --deploy` starts existing code at the deployment interview.**
3. **`vibey deploy start PROJECT_ID` deploys a finished project.** It drops `[deploy] skip`.
4. **Both new edges out of `intake` are guarded.** `intake → review` needs the statement that
   the code exists; `intake → deploy` needs the deployment opt-in. No other path skips ahead.
5. **Deployment stays a person's choice (ADR-0014).** Typing `--deploy` or `deploy start` is
   the explicit opt-in, and the ledger records who and how (`source: deploy.start`). These are
   host commands only: no hub route, MCP tool or chat command offers them.

## Consequences

- Deployment still ships the declared placeholder image, not the project's code. The commands
  say so.
- A REVIEW of code vibey did not build has no BUILD evidence, and its artifacts say the cycle
  is unmeasured (sub-doctrine 10.f). Its automated checks are the ones REVIEW already runs.

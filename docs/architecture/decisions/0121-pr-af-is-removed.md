# 0121 — pr-af is removed; vibey's own lanes review

**Status:** accepted · **Date:** 2026-12-22 · **Supersedes:** ADR-0090 · **Cites:** sub-doctrines 8.b, 10.e

## Context

ADR-0090 made Agent-Field's `pr-af` the declared default exact-head reviewer, reaching a
DeepSeek model through OpenRouter, while vibey's own lanes could not yet judge a whole pull
request. On 2026-12-22 the operator switched this repository to Claude, signed in with
`CLAUDE_CODE_OAUTH_TOKEN`, and confirmed that its verdict reaches the gate and can pass it.
The gap ADR-0090 named is closed, so a second paid reviewer, its third-party checkout and its
key are cost without a use.

## Decision

Remove `pr-af`: its classes, its two workflow jobs, its `[pr_automation.pr_af]` table and the
OpenRouter secret wiring. The exact-head review is the sovereign lane, the declared paid
review, or both.

A configuration that still sets `[pr_automation.pr_af] enabled = true` is refused with a
message naming the table. Ignoring it would change a repository's reviewer without saying so.
A leftover table that is not enabled is ignored.

## Consequences

This is a breaking change for an adopter who enabled `pr-af`. The `OPENROUTER_API_KEY`
repository secret is no longer read and can be deleted by its owner. Check runs that an
earlier version left under the `pr-af review` job names are still recognised as vibey's own.

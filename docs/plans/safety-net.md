# Safety net: closing the documented gaps (2026-12-19)

Specification for `feat/safety-net`. Each item names the documented gap, what was verified
against `origin/develop` (6e4af1865) before any code, what was built, and what remains. Status
claims name their object and source (sub-doctrine 10.f).

## 1. Command guard

**Gap.** `domain/command_guard.py` has a regex deny-list that nothing calls
(`architecture-and-roadmap.md` §11/§12, `domain-model.md` §19, `implementation-plan.md` 9.2).

**Verified.** The loop engines (claudeloop, codexloop, gptossloop, qwenloop) are separate
processes that run their own shell tools. vibey launches them (`infrastructure/engines/
loop_process_adapter.py`, `argv.py`) and reads their events afterwards (`loop_events.py` maps
`chatter.tool` to `TOOL_INVOKED`); it never sees a command before the engine runs it. The only
point that mediates a tool call is inside the runner: claudeloop's `ToolApprovalGate.can_use_tool`
(`src/vibey_runners/claude/src/claudeloop/infrastructure/tool_approval.py`), used in `manual`
permission mode only. A runner may not import `vibey`, so it cannot call `domain/` directly.

**Built.** `CommandClassifier` (class) + `CommandClassifierInterface`, pure, returning a typed
`CommandVerdict` (`allowed`, `rule_id`, `severity`, `description`). On top of the original table
it blocks: a recursive `rm` of a path outside the worktree (absolute, `..`, `~`, `$VAR`), a
redirect / `tee` / `cp` / `mv` / `rsync` that writes outside the worktree and the run's allowed
roots, and `curl|wget ... | sh`. `scan_command` and `CommandSecurityPolicy` are unchanged.
The module says what it is: a tripwire for the unambiguous cases, not a sandbox.

**Not built (deliberately).** No call site. Inventing a hook in `application/` would guard
nothing, because vibey does not mediate the command. The wiring plan: (1) a runner-side tool gate
that carries the rule table as data (the runner cannot import `vibey`; the table would be a
shared `vibey-runners-common` module or a rendered artifact kept in sync by a test), called from
`can_use_tool` in every permission mode that can run `Bash`; (2) `isolation = "container"`
remains the real boundary; (3) a detective sweep over `TOOL_INVOKED` events is possible without
the runner but only reports after the fact, so it is not claimed as prevention.

## 2. Failover seeding, and 3. other capacity paths

**Gap.** "Seeding the failover's gated brief into the next job's session" is not built
(`architecture-and-roadmap.md` near line 46; ADR-0070). CLAUDE.md: when an engine hits
`CreditsExhausted`, vibey produces a `HandoffBrief`, gates it and seeds the next engine.

**Verified: every path on which an engine's capacity rejection moves a job.**

| Path | Brief produced and gated? | Next engine seeded? |
|---|---|---|
| Wind-down, exit 75 (`wind_down.py`) | yes (STRICT x3, FULL_TRANSCRIPT, HUMAN) | yes, `seed_prompt` in the follow-up job |
| Capacity Defer, failover on (`engine_failover_coordinator.py`) | yes, but only to decide; the brief was dropped | **no** (the gap) |
| Capacity Defer, failover off, not probeable or target off (the default) | **no**: `RotationHandoffService.handle_capacity_rejection` builds a dict summary and has no caller | **no** (a second gap: state silently dropped) |
| Engine failure rotating a retried job | no | no |
| Driver-level failover (`driver_failover.py`) | yes (its own gate) | out of scope here |

**Built.** `RotationSeedService` (+ interface). `JobRecord.assigned_engine` is the engine that
last held the job (selection overwrites the stored value, not the record the handler is given).
When `BuildImplementHandler` runs a job on a different engine than that, the service writes this
cycle's BUILD ledger to `<worktree>/.vibey/handoff/ledger.jsonl`, gates a floor brief over it, and
the rendered brief goes in front of the item's prompt. A gate that ends in HUMAN parks the job on a
`handoff_gate_failed` gate (never a silent partial). The takeover is recorded as an
`ArtifactProduced` event of type `vibey_rotation_seed`. A wind-down follow-up carries its own seed
and is never seeded twice. The brief is re-derived at each claim, so replay is safe.

**Not built.** The brief is the deterministic floor, not a model-written one. A handback after a
probe seeds the same way (any engine change on a retried job) but has no dedicated test of its
own beyond the generic takeover.

## 4. `_guard_build_to_review`

**Verified (a real gap).** `evaluate_transition` is called from `design_acceptance`,
`visual_acceptance` and `abandonment` only. `build_integrate_handler._maybe_enter_review` moves
BUILD to REVIEW with a bare compare-and-set once no BUILD job is unsettled; nothing assembles
`integration_green`, `criteria_with_passing_tests` or `build_savepoint_exists`, so the guard is
never evaluated in production. The same is true of REVIEW to DONE, DEPLOY_DESIGN to DEPLOY_EXECUTE,
DEPLOY_EXECUTE to DEPLOY_REVIEW and DEPLOY_REVIEW to DONE.

**Built.** A ratchet in `tests/meta/test_phase_guards_at_every_transition.py`: the exact list of
call sites that move a guarded edge without `evaluate_transition` is pinned; a new bypass fails,
and wiring one fails until its entry is removed.

**Not built.** Wiring BUILD to REVIEW needs real evidence for three facts. Faking them would
make the guard a verdict with nothing behind it (sub-doctrine 10.f), so it is named, not done.

## 5. Spend-gate parity

**Verified (a real gap, now closed).** Every remote caller reaches a gate through
`HubService.answer_gate` (HTTP `POST /gates/{id}/answer`, `vibey mcp`'s `vibey_answer_gate`, ACP,
the chat). It authorised `answer` plus `spend` for the kinds in `SPEND_GATE_KINDS`, but the REVIEW
phase's deployment opt-in is a plain `choice` gate (`options = (local_only, deploy)`), not in that
set, so an `answer`-only principal, which is exactly the agent's default (`AGENT_DEFAULT_SCOPES`),
could answer it and opt a project into deployment. The ACP prompter and the digest already treated
it as host-only; the hub did not enforce it. **Fixed:** `HubScopePolicy.is_spend_gate(kind,
options)` recognises it by its options, and `answer_gate` passes the gate's options and the answer. Saying no (`{"choice": "local_only"}`) spends nothing, so an `answer`-only principal may still decline; only opting in needs `spend`.

Other answerers, classified in `tests/meta/test_gate_answer_entry_points.py`: `vibey answer` and
`vibey retry` (the host's own process), gate timeouts and auto-answers (declared by the project,
12.d), and the Kubernetes operator (answers from the custom resource; governed by cluster RBAC,
no hub scope applies; noted, not changed).

# 0070 — Failover to the sovereign engine, and handback on a recorded probe

**Status:** accepted · **Date:** 2026-09-25 · **Cites:** sub-doctrines 8.a, 8.b, 10.f, 10.h, 12.c, 12.d, SD-01 v1.0 §4 · **Related:** ADR-0005, ADR-0015, ADR-0038, ADR-0063, ADR-0064 · **Evidence:** `develop` at `0823cdfd` (ULTRA, #1161, merged), read 2026-09-25; code.claude.com/docs/en/hooks#stopfailure, read 2026-09-25

**Owes:** the advertised ADR count in `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `README.md`
and `docs/index.md`, and a nav entry in `properdocs.yml`, all done in the change that
carries it.

**Numbering:** 0070 was the next free number on `develop` when this was pushed (0001–0069
present; #1161 landed as ADR-0063, not 0070 as once planned). If another open change
merges first with 0070, the second to merge renumbers.

## Context

The operator asked that when a paid model runs out of tokens -- including the *driver*,
the Claude Code session steering the work -- the work continue at once on gptossloop at
ULTRA effort, losslessly, and that it come back to the same Claude Code session once the
paid model is available again (a Claude Code limit that resets on a Tuesday, say).

Three rules already bind this: a capacity rejection outranks a completion claim;
`CreditsExhausted` never has a `resets_at`; and every handoff passes the no-loss gate
(retry, then full transcript, then a human gate -- never a silent partial). Status is
evidence-bounded (10.f): a clock reaching a stated reset time is not evidence that the
paid model answers.

What Claude Code actually signals, from its own documentation (read 2026-09-25, not
guessed): the **`StopFailure`** hook "runs instead of Stop when the turn ends due to an
API error", receives `error` -- one of `rate_limit`, `overloaded`,
`authentication_failed`, `oauth_org_not_allowed`, `account_on_hold`, `billing_error`,
`invalid_request`, `model_not_found`, `server_error`, `max_output_tokens`,
`cloud_credential_error` or `unknown` -- plus optional `error_details` and
`last_assistant_message`, alongside the common `session_id`, `transcript_path` and
`cwd`. "Claude Code ignores the hook's output and exit code." The documentation exposes
no machine-readable reset time: `--output-format json` carries none. Sessions resume
non-interactively with `claude -p --resume <session-id> "<prompt>"`.

## Decision

1. **One pure policy for both levels** (`vibey/domain/failover.py`). `rate_limit` is
   `WindowExhausted(resets_at=None)`; `billing_error` is `CreditsExhausted()`, with no
   clock; the three account errors are `AuthenticationFailed`, which plans no failover
   (waiting and switching engines cannot fix a credential); every other error type is
   not a capacity rejection. A capacity rejection plans a failover to
   `[failover] target_engine` (default `gptossloop`) at `target_effort` (default
   `ULTRA`, ADR-0063), with the earliest probe time: a window's `resets_at` when one is
   known, else now plus `probe_interval_seconds`. `resets_at` only *schedules* the
   probe.
2. **Three trusted ledger kinds**: `EngineFailedOver`, `EngineProbed` (ok or not) and
   `EngineHandedBack`, withheld from publication. The failover's state is projected from
   them, never held elsewhere; only trusted records count, and a new failover resets the
   probe.
3. **Handback only after a recorded successful probe.** The probe is recorded first,
   and the handback is allowed only when an `ok` probe is recorded after the latest
   failover -- and, when the failover names the engine that ran out, a probe of *that*
   engine. A probe that exits non-zero, prints no JSON, or reports `is_error` is a
   failed probe, recorded as one.
4. **The no-loss gate in both directions** (`vibey/domain/driver_brief.py`). The driver's
   brief names the whole transcript -- path, line count, SHA-256 -- and the repository
   head, and the gate checks it against the transcript as it stands: STRICT up to three
   times, then FULL_TRANSCRIPT with the transcript copied into the worktree, then HUMAN,
   which parks: a `PARKED-*.md` brief is left for a person and nothing is started.
5. **The driver level.** `vibey driver hook` is the `StopFailure` hook's command (no
   matcher; the classifier ignores what is not capacity). It writes the gated brief
   under `<worktree>/.vibey/driver/`, appends `EngineFailedOver` to the driver's own
   append-only, hash-chained `ledger.jsonl` *before* starting `gptossloop run <brief>`
   detached, and a second hook for an active failover records and starts nothing.
   `vibey driver probe`, run by a launchd agent or a systemd user timer that
   `vibey driver timer` writes (and the operator loads), probes when due, and on a
   recorded success winds gptossloop down (a failed wind-down resumes nothing and is
   retried on the next tick, so two engines never share a worktree), gates the return brief -- listing the commits
   made while the driver was away -- appends `EngineHandedBack`, and resumes the same
   session with `claude -p --resume <session-id>`. The driver is a Claude Code session,
   not a vibey project, so its records live beside its worktree, not in Postgres.
6. **Everything is a key.** `[failover]` in `vibey.toml`: `enabled`, `target_engine`,
   `target_effort`, `probe_interval_seconds`, and the four argv templates
   (`sovereign_argv`, `sovereign_wind_down_argv`, `probe_argv`, `resume_argv`) with
   `{brief}`, `{cwd}`, `{run_id}`, `{session_id}` and `{prompt}`. An unknown key or a
   wrong type is refused by name.
7. **Unattended bounds (12.d).** The sovereign engine is told to commit on the current
   branch and not to push, merge or open a pull request; the returning session is told
   to review every commit it made. Nothing here writes a protected branch or skips a
   gate.

## Consequences

- The driver keeps working through a limit instead of stopping, and comes back to the
  same conversation, with the commits made meanwhile named for review.
- A reset time the operator knows but Claude Code does not expose cannot be read; the
  probe interval stands in, and costs one one-word paid call per interval while a
  failover is active.
- **The engine level** is `EngineFailoverService` (`vibey/application/engine_failover.py`)
  with `PostgresFailoverStore`: the same policy, the project's own `HandoffBrief` gate
  (`produce_and_verify_handoff`), the three kinds in the Postgres ledger, and a decision
  carrying the requirement the next selection honours -- `target_effort`, the exhausted
  engine excluded -- for `SelectingEngineProvider`. A handback without a recorded ok
  probe raises `HandbackRefused`.
- **The engine level is wired (2026-12-18).** `bootstrap.build_full_worker` composes it
  once per worker (`EngineFailoverSeams`), from the project repository's own `vibey.toml`
  `[failover]`:
  - `EngineFailoverCoordinator`, called by `RotationRecordingHandler` after the engine's
    circuit is opened, turns a capacity Defer from claudeloop into `fail_over`. A failover
    that is recorded or already active leaves the Defer; one whose no-loss gate ends in
    HUMAN returns `Park` with a `failover_gate_failed` gate (never a worker waiting on a
    person). `FailoverHandoffGate` builds the gate's brief producer, range reference and
    budget from the ledger it reads, and retries a bounded number of times when a parked
    result coincides with the ledger having moved (rule R6 would otherwise report a stale
    range as a gate for a person).
  - `EngineFailoverGuard` and `SelectingEngineProvider` confine selection to the target at
    `target_effort` while a failover is active, and fall back to normal rotation if the
    confined selection finds nobody eligible: a failover never strands a project.
  - `EngineFailoverProber` runs when a job is selected. Once the probe is due it runs ONE
    `probe_argv` through the driver's `ProcessPort`, judged by the same `ProbeVerdictReader`
    the driver uses, records it for the exhausted engine, and on an ok probe calls
    `hand_back`. A failed probe waits another `probe_interval_seconds`. A handback whose
    gate ends in HUMAN opens a project-level `handback_gate_failed` `human_gate` row and
    stops probing until it is answered.
  - Only when `[failover] enabled` and the target is switched on in the worker's pool
    (ADR-0107; sub-doctrine 12.d: a runner nobody enabled is never started on a failure).
    Otherwise rotation is byte-for-byte what it was, and the worker logs why.
  - The handback ends the confinement; it does not close the paid engine's circuit. That
    circuit recovers on its own schedule (ADR-0005), and a switched-on `gptossloop` is
    still preferred first by sub-doctrine 8.a once the failover is over.
  - **A project repository is untrusted input (SD-01 s.4), found in review and fixed.** The
    first wiring read `[failover]` from `<repo>/vibey.toml` and ran its `probe_argv` in the
    worker, so a hostile repository could choose a command the worker executes with the
    worker's environment. Now the project worker takes every argv template only from the
    operator's own `vibey.toml` (`UserConfigFolder`) or the vetted defaults; from the
    repository it accepts the four switches `enabled`, `target_engine`, `target_effort` and
    `probe_interval_seconds`, and a repository carrying `probe_argv`, `sovereign_argv`,
    `sovereign_wind_down_argv` or `resume_argv` is refused by name when the worker is built
    (`FailoverSettingsLoader.load_layered`). The probe runs with a minimal environment
    (`SYSTEM_ENVIRONMENT` through `ChildEnvironment`: never vibey's DSN, the worker's tokens or
    `ANTHROPIC_API_KEY`) under a 120 second bound.
  - **The probe's working directory decides what it executes (second finding, fixed).**
    `claude -p` loads `.claude/settings.json`, hooks and `CLAUDE.md` from where it runs, and
    the first fix ran it in the shared system temporary directory, which any local user can
    write. The probe now runs in `<state folder>/failover-probe/`, a directory the worker
    makes itself (`ProbeDirectory`): mode 0700, owned by this user, not a symlink and empty,
    checked and made so before every probe -- a planted file, a symlink or loose permissions
    are removed (a link is removed, never followed), and a directory that belongs to someone
    else refuses the probe rather than being adopted. The default `probe_argv` also carries
    `--setting-sources user` and `--strict-mcp-config`; both appear in `claude --help` (Claude
    Code 2.1.289). What was not verified: that they change a live probe's behaviour (no real
    `claude -p` was run against a planted settings file), and that `--setting-sources user`
    leaves every login method working; the directory, not the flags, is the control that
    rests on code we test. A
    Claude Code login that lives in the user's home (the keychain, OAuth) works; one that
    depends on `ANTHROPIC_API_KEY` in the environment fails its probe until the operator's
    `probe_argv` supplies it, which keeps the project on the target rather than hand back on a
    probe that proved nothing. The driver is unchanged: it runs as the operator in their own
    worktree.
  - Not done here: ULTRA is a selection-level effort only (no ULTRA run is started); it is
    the next wave's. The brief is seeded since the safety-net change: when the target engine
    takes the retried job over from the one that ran out, `application/rotation_seed.py`
    writes the cycle's BUILD ledger to the worktree, gates a brief over it (STRICT x3,
    FULL_TRANSCRIPT, then a human gate) and puts it in front of the item's prompt, the way a
    wind-down's follow-up is seeded. The same applies to any rotation, failover or not.
- A driver handback that parks is retried on the next tick with a fresh brief; a
  recorded park that stops the timer until a person clears it is a follow-up.
- `StopFailure`'s payload beyond the documented fields is not relied on; if Claude Code
  later exposes a reset time, it may schedule the probe and nothing more.

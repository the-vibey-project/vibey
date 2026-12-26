# GEMINI.md

<!-- Generated from docs/agents/instructions.toml by scripts/agent_instructions.py -- edit that file, not this one. `python scripts/agent_instructions.py check` fails when they differ. -->

`vibey`: a queue-based, six-phase conductor for autonomous software delivery.
Orchestrates claudeloop and codexloop (plus the local
runner's two engines: `gptossloop`, the sovereign failover on GPT-OSS 20B, and opt-in
`qwenloop` on Qwen) via PostgreSQL queue with lossless handoff. All three runners live in
this repository as the `claudeloop`, `codexloop` and `qwenloop` contexts of `src/vibey/`. One package, `vibey-engine`; Python 3.12+; version held below 1.0 by `[version] max_major = 0`.
Context-bearing material follows the microslice contract of ADR-0075
(`docs/context-microslices.md`). Facts only — procedures live in `.agent/rules/`
(mirrors of `.claude/skills/`, `.cursor/rules/` and `.agents/skills/`).

## Non-negotiables

- Never block on a human. `ask_question` equivalent is a parked job plus a
  `human_gate` row, not stdin.
- Credits ≠ rate-limit window. `CreditsExhausted` has no `resets_at` —
  enforced by type, property test, and DB CHECK constraint.
- Capacity rejection outranks a completion claim.
- `domain/` stays pure: no I/O, no async, no clock, no network
  (`tests/domain/test_domain_purity.py`, AST walk). Imports: stdlib and
  `vibey.domain` itself only; `vibey.bootstrap` and `vibey.infrastructure.bootstrap`
  carry the Azure SDK and OpenTelemetry, so the import contract keeps them out of
  `domain/` — use them from `infrastructure/`. `import-linter` enforces.
  ADR-0017, ADR-0115.
- Dogfood the family. If the family ships a capability, use it; a second
  implementation needs a written capability-gap reason at the call site, and
  the fix is to add it to ours. ADR-0017; sub-doctrine 10.e.
- Everything-as-code, never less generic. Declare it in the repo and reconcile
  from it — no settings page, no one-off `gh api`. Never change anything to a
  less generic or less configurable state. ADR-0018; sub-doctrine 12.c.
- A governing rule is a ratified sub-doctrine, or it is not a rule. File it
  under one of the sealed Twelve in `docs/governance/doctrines.md`,
  ratified by the operator's merge (Constitution Article II.3, under Article I.1).
  An ADR records the decision; the canon records the law. ADR-0020.
- CDD always encloses SDD and TDD: ground every change in the tracked
  repository, test it, inspect the evidence, and iterate toward delivery. Each
  iteration classifies convergence or divergence; divergence requires a bounded
  reconvergence path, otherwise it is abandoned. A marker or generated file is
  not completion. The confirmed core is the nucleus and project/phase/epic/item
  are living orbitals; nucleus-only means complete with no further change or
  dead and no longer maintained. Project atoms form chemical structures, and a
  suite of suites may be alive in the digital realm as a software organism when
  identity, feedback, adaptation, repair and exchange are evidenced. ADR-0039;
  sub-doctrines 9.c–9.d.
- Status is evidence-bounded: name the object, evidence source and cutoff;
  active, blocked, failed, verified and published are distinct. ADR-0040;
  sub-doctrine 10.f.
- AI self-reference is I; inclusive we is direct: in every model-authored response, refer to yourself only
  in first-person singular and address the operator in second person. Inclusive `we` is
  allowed only in direct speech to the operator when it explicitly means both of you; never
  use it for yourself alone, in self-talk, or in your hidden thinking and reasoning channel,
  and never use a third-person role label for yourself. ADR-0089; proposed sub-doctrine 12.m.
- Unattended authority is bounded by a gate, never by judgement: a standing grant
  to act while the operator is away covers the work named and never an
  irreversible act, a protected branch written directly, or a gate routed around
  (no `--no-verify`, no `--admin`, no means whose purpose is to make a check stop
  applying). Overnight work lands as a pull request through
  the merge train or it does not land. Repair is not authorship; where a lane's
  output is net-negative, revert and re-queue. Declining is a reportable outcome.
  ADR-0046; sub-doctrine 12.d.
- The operator's standing grant is declared in `[autonomy]` in `.vibey-gh.toml`:
  while `standing_grant = true`, work fully autonomously (build, test, open pull
  requests and land them through the merge train, keep the queue moving) and
  replace a step that needs a person with a declared TOML gate. Its `never` list
  and the SD-01 §6 floor hold: no bypass, no self-approval, no irreversible
  real-world act without a person, no self-ratified doctrine.
- Toil that can be fully automated is, no exceptions: anything a human would do
  *again* (remembering, ordering, repetition, transcription). Fully — a
  half-automation that still needs a remembered step is worse than none; where
  it cannot be whole, automate the check that says the step was missed. The
  judgement is never automated away. Automation that reports success it did not
  observe is a liability wearing its clothes. ADR-0047; sub-doctrine 12.e.
- Consume the whole gap and prove the span: a job reading an accumulating
  record reads everything since its own last run. A timestamp is not a
  watermark (same-instant and late records fall through silently); use a byte
  offset or identity set, advanced only after the data is durably recorded --
  at-least-once, de-duplicated by identity. An unreadable source is reported
  and the watermark left unmoved, never stepped over. A figure computed over an
  unknown subset is not evidence. ADR-0048; sub-doctrine 10.g.
- Work outlives the machine: work in progress lives on durable storage (the
  storm home: `VIBEY_STORM_HOME`, else `~/git/vibey-storm` on macOS or
  `~/.local/share/vibey/storm` on Linux; never `/tmp` or `$TMPDIR`, and the storm
  tools refuse volatile paths with exit 78) and is committed and pushed to a draft
  PR at least every 30–45 minutes. ADR-0057; sub-doctrine 10.h.
- Code lives in classes, one per file; each behaving class names its interface as its
  base (`services/x.py` -> `services/interfaces/x_interface.py`). Shells (models,
  contracts) need none. No module-level functions; `__init__.py` empty. ADR-0117;
  sub-doctrine 9.b.
- One package `src/vibey/<layer>/<context>/{models,contracts,services,repositories,controllers,interfaces}`;
  tests mirror it in `tests/`; nothing but code under `src/`. ADR-0115/0118/0119;
  sub-doctrines 9.j-9.l.
- Every new architecture rule is both an ADR and a sub-doctrine. ADR-0020.
- TypeScript, never JavaScript: no JavaScript is written by hand, with no
  exemption for config, scripts or tests. A `.js` that must exist is compiled by
  `tsc` from a named `.ts`, banner-marked, declared in `scripts/typescript_artifacts.toml`
  and recompiled in CI (`tests/meta/test_typescript_artifacts.py`); regenerate with
  `python3 scripts/typescript_artifacts.py`. ADR-0088; sub-doctrine 9.f.
- No-loss handoff gate is not negotiable. Failed gate → retry, escalation to
  full-transcript mode, or human gate — never silent partial.
- Every job is idempotent under replay: workers die, the lease expires, and
  another worker picks it up.
- Ledger is append-only: no updates, no deletes; corrections are new events.
- Conventional Commits enforced by pre-commit hook.
- Run `git commit` and `git push` in the foreground and wait for them. Never edit a file in
  a worktree while a git hook runs there: pre-push hooks test the working tree, so a file
  written mid-run fails the push with `files were modified by this hook` while the suite itself
  passed. It reads as a test failure and is not one.
- Never implement on `main`. PRs squash into `develop` via the merge train
  (`vibey-gh merge-train`); `vibey-gh promote` rebase-merges `develop` into
  `main` (linear history). `develop` → TestPyPI, `main` → PyPI, for `vibey-engine`
  (`vibey-engine.yml`, the `Release` workflow) (ADR-0069). A successful
  `Release` on `main` is followed by the `vibey-v<version>` tag and GitHub Release
  (`github-release.yml`) and the distributions `release-binaries.yml` attaches to it.
  ADR-0028.
- Sovereign self-hosted free is the default on every surface except engines; paid is declared-only
  elsewhere. Each operational surface has one vibey-owned protocol and an always-on sovereign
  default adapter (cloud OpenStack, forge Forgejo, tickets Plane, docs BookStack, secrets
  Bitwarden, files Nextcloud, email Forward Email, SMS Fossify Messages, messaging Matrix with
  Element). Paid platforms (azure/aws/gcp, github/gitlab/bitbucket, and the rest) are declared-only
  relays through the sovereign host and are never a default. Engines default to the Claude Code
  CLI (`claudeloop`), with `gptossloop` the sovereign failover (ADR-0107; sub-doctrine 8.b,
  ADR-0042).

## Layer map

```
domain → application → infrastructure → cli, tui
                                  ▲
                    vibey.bootstrap (layer)
                   (the sole composition root)
```

Dependencies point inward. `import-linter` enforces. Eight of the nine layers
(all but `tui/`) carry a 100% branch coverage floor — separate CI gates 4a-4h for
domain, application, infrastructure, cli, capabilities, jsonrpc, mcp and bootstrap. They
are held at the full tier; a push and a narrowed pull request run the affected tests and
`vibey-gh cover-changed` (changed lines and branches covered). ADR-0023, amended 2026-12-19.

One package, `vibey-engine`, no uv workspace (ADR-0115): `src/vibey/<layer>/<context>/`
with layers domain, application, infrastructure, cli, tui, capabilities, jsonrpc, mcp,
bootstrap and contexts engine, claudeloop, codexloop, qwenloop, runners, gh, bootstrap,
skills (`[tool.vibey.layout]` in `pyproject.toml`). The former tenants are contexts:
runners-common is `runners`, vibey-gh is `gh`, vibey-skills is `skills`, vibey-bootstrap
is `bootstrap`. Tests mirror `src/` under `tests/`; scripts live in `scripts/`; console
script names are unchanged. `.importlinter` is generated by
`python scripts/importlinter_contracts.py render`. Sibling GitHub repos and the separate
PyPI names are gone (ADR-0037, ADR-0069, ADR-0115).

## Phases

Six phases plus optional visual interstitial: INTAKE → ① DESIGN → [VISUAL_DESIGN] →
② BUILD ⇄ ③ REVIEW. After ③: deployment opt-in → ④ DEPLOY_DESIGN → ⑤ DEPLOY_EXECUTE →
⑥ DEPLOY_REVIEW → DONE(deployed); or deployment opt-out → DONE(local).
Interactive: ①, ③, ④, ⑥, VISUAL_DESIGN. Autonomous: ②, ⑤.

## Queue and engines

- **Queue:** PostgreSQL 14+, never SQLite (`FOR UPDATE SKIP LOCKED`, ADR-0002);
  CI exercises 14–18, the Helm chart defaults to 17.
- **Engines:** the default is **`paidloop`**, default adapter **`claudeloop`** (the Claude Code CLI,
  ADR-0107); `codexloop` is the other paid adapter. Local engines are **opt-in** by their switch:
  `gptossloop` (GPT-OSS 20B, `VIBEY_FEATURE_GPTOSSLOOP=1`), the sovereign **failover** target;
  `qwenloop` (`VIBEY_FEATURE_QWENLOOP=1`); `claudeloop-local` (`VIBEY_FEATURE_CLAUDELOOP_LOCAL=1`)
  (ADR-0064). A switched-on local engine is preferred under sub-doctrine 8.a: SWRR runs within the
  LOCAL tier and the paid pool is the fallback (ADR-0038; rotation via `SelectingEngineProvider` →
  `EngineSelector` → `domain/rotation.select()`, ADR-0005). `VIBEY_OLLAMA_URL` is the one local
  endpoint setting.
- **Sovereign default model:** Heretic v2 of GPT-OSS 20B (Ollama tag
  `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE`), not stock
  `gpt-oss:20b`; `VIBEY_SOVEREIGN_MODEL=heretic|stock` picks the build and
  `VIBEY_OLLAMA_MODEL` overrides it. ADR-0099.
- **Two loops** (8.c): `paidloop` (PAID tier, the default, engine `claudeloop`) and `sovereignloop`
  (LOCAL tier, opt-in); one locked capability bundle across both (`vibey loops`, ADR-0103).
- **Handoff:** when `CreditsExhausted`, vibey verifies brief against no-loss
  gate (10 rules: R1–R10), writes full ledger to receiving worktree, seeds
  next engine.

## Hub, MCP and ACP

- **Hub:** `vibey serve` (ADR-0068), `/api/v1` on loopback `127.0.0.1:8765`; a LAN
  address needs `--host` and `[hub] lan = true`. `vibey hub start|stop|status|pair|devices|revoke`;
  devices pair with a 120-second 6-digit code and sign every request (ADR-0071).
- **Scopes:** host token `<state_dir>/token` holds every scope; the agent token
  `<state_dir>/agent.token` holds `[hub] agent_scopes` (default `view`, `answer`,
  `run`, `acp_sessions`, `web`; never `spend`, `bump`, `workflows`). Nothing in
  `NEVER_FROM_THE_HUB` is reachable from the hub (`domain/hub_scope.py`).
- **Other tools:** `vibey mcp` (stdio MCP over the hub, ADR-0100), `vibey acp` (ACP
  agent plus user services, ADR-0101), `vibey connect` (writes the registration for
  Claude Code, Claude Desktop, Codex, Cursor, VS Code, Gemini CLI or Zed).
- `vibey -v` prints the versions; verbose is `-d` (`-dd`, `-ddd`).

## Commands

```bash
# Once per clone (its worktrees share it), before the first commit: the whole contributor
# environment in one idempotent command -- `uv sync --extra dev`, the pre-commit framework's
# pre-commit, commit-msg and pre-push hooks, then vibey-gh's provenance hooks, a check that
# the test database is reachable, and an advisory `vibey doctor`. `vibey-gh install` alone
# installs only the provenance hooks: no local gate then runs on commit or push. Without the
# provenance hooks nothing adds the `Made-With:` trailer, and CI's Provenance check fails the
# pull request. Safe to re-run; `--check` changes nothing; `uv run vibey-gh check` says if the
# hooks held.
uv run --extra dev vibey-gh setup

# CI job `uv-lock` (runs first)
uv lock --check

# CI job `lint` ("Lint and static gates", after `uv-lock`; every heavy job waits for it):
# Gate 0a (TypeScript artifacts), Gate 0, Gates 1, 2, 3, 3b and 5
uv sync --extra dev
uv run vibey-gh corpus-index --check
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src/vibey
uv run python scripts/static_gates.py
uv run lint-imports

# The gate ladder (ADR-0120, sub-doctrine 9.m): `[gates]` in .vibey-gh.toml declares five levels,
# each holding the one below: commit < push < PR into a feature branch < PR into develop < PR into
# main (also pushes, the nightly, dispatches). `uv run --extra dev vibey-gh gates list` shows them.
#
# What `git push` runs (level `push`, scripts/prepush_tier.py): the tests the change can affect, with
# branch coverage on the changed lines, beside lint-imports, mypy and the commit-level checks. Not the
# eight floors, bandit or pip-audit. `VIBEY_PREPUSH_FULL=1 git push` runs the release level. The
# affected-tests map it reads is built once with `uv run --extra dev vibey-gh test-impact build`;
# without one the selection is the full suite. After editing a file under src/vibey/, run
# `uv run --extra dev vibey-gh cover-changed --files <file>` and cover what it prints.
# CI: the suite runs split over the `Test shard i/4` jobs (`VIBEY_SHARD`); job `gates` combines their
# coverage and runs the per-layer 100% gates (Gate 4), the diff-coverage gate, bandit and pip-audit.
# Below the release level a pull request whose change the selection can narrow runs the selected
# tests in `gates` instead (any doubt runs everything).
# (The test services are postgres:17 and rabbitmq; the broker tests skip without it.)
# Single test run with coverage, then per-layer 100% gates
uv run pytest -q -p no:cacheprovider --cov=vibey --cov-branch --cov-report=
uv run coverage report --include='src/vibey/domain/*' --fail-under=100
uv run coverage report --include='src/vibey/application/*' --fail-under=100
uv run coverage report --include='src/vibey/infrastructure/*' --fail-under=100
uv run coverage report --include='src/vibey/cli/*' --fail-under=100
uv run coverage report --include='src/vibey/capabilities/*' --fail-under=100
uv run coverage report --include='src/vibey/jsonrpc/*' --fail-under=100
uv run coverage report --include='src/vibey/mcp/*' --fail-under=100
uv run coverage report --include='src/vibey/bootstrap/*' --fail-under=100

uv run bandit -q -c pyproject.toml -r src/vibey --exclude src/vibey/infrastructure/gh,src/vibey/cli/gh,src/vibey/infrastructure/bootstrap
uv run bandit -q -c pyproject.toml -ll -s B101,B404,B603,B607 -r src/vibey/infrastructure/gh src/vibey/cli/gh src/vibey/infrastructure/bootstrap
uv run pip-audit --skip-editable

# CI job `python-compatibility` (Python 3.13 and 3.14; the shards above are 3.12): the whole
# suite, once per version in three shards, no coverage floors
uv sync --extra dev --python 3.13
uv run --python 3.13 pytest -q -p no:cacheprovider

# The shape gate (ADR-0117..0119; red by design until the class conversion lands) and the
# generated import contracts (`render` rewrites `.importlinter`; `check` fails on drift)
uv run python scripts/source_shape.py
uv run python scripts/importlinter_contracts.py check
```

CI (`.github/workflows/ci.yml`) also runs `noloss` (the no-loss property suite
at 10,000 examples), `postgres-compatibility` (the database suite on PostgreSQL
14–18), `image` and `image-arm64` (each `Image contract - …`
step asserts one claim the Dockerfile makes), `chart` (Helm lint and golden
render of every profile) and `cluster-smoke` (Helm install on minikube; each
`Contract - …` step asserts one cluster behaviour). `python-compatibility` runs the
whole suite on Python 3.13 and 3.14. A pull request into a feature branch runs `uv-lock`,
`plan`, `lint`, the suite and `gates` only (published as `gates (feature)` and `CI result (feature)`,
so they satisfy no protected branch), and `retarget.yml` reruns CI when a base moves. `docs` builds the site with
`properdocs build --strict`, and `ci-result` ("CI result") fails unless every job
succeeded or was skipped. The develop ruleset requires `gates`, `Lint and static gates`,
`No-loss property suite (10,000 examples)`, `No skip markers`
and `CI result` (`.vibey-gh.toml [rulesets.integration]`). Which of these run is decided by the
`plan` job (`vibey-gh ci-areas` over `.github/ci-areas.toml`): a pull request into
develop runs only the jobs its diff can affect, on a small matrix; anything aimed at
main, and the nightly `schedule` (06:17 UTC, on develop's tip) run every job on the full
matrix (develop has no merge queue: `vibey-gh merge-train` merges one pull request at a
time with `gh pr merge`, squash only, once the required checks and approval are in). The nightly is skipped when develop's tip is the head of
the last green nightly, and a red one keeps one tracking issue open (`nightly-report`,
`vibey-gh ci-nightly`).

## Surfaces

| Need | Go to |
|---|---|
| Procedures | `.agent/rules/`, `.claude/skills/`, `.cursor/rules/`, `.agents/skills/` |
| Comprehensive architecture diagram | `docs/project.mmd` |
| Formal model (research paper) | `docs/paper.md` — https://the-vibey-project.github.io/vibey/main/paper/ · https://the-vibey-project.github.io/vibey/main/paper.pdf |
| Documentation as a book | https://the-vibey-project.github.io/vibey/main/book.pdf · https://the-vibey-project.github.io/vibey/main/book.epub · https://the-vibey-project.github.io/vibey/main/book-print.html |
| Governing law (doctrines, constitution) | `docs/governance/doctrines.md`, `constitution.md` (index: `docs/governance/corpus-index.json`) |
| Picking the project up cold (sub-doctrine 10.l) | `docs/continuation/` |
| CLI reference | `docs/reference/cli.md` |
| `vibey.toml` schema reference | `docs/reference/configuration.md` |
| Hub HTTP API | `docs/reference/hub-api.md` |
| Driving vibey from an editor or another LLM | `docs/guides/acp.md` |
| Architecture | `docs/plans/architecture-and-roadmap.md` |
| Domain model | `docs/plans/domain-model.md` |
| Handoff protocol | `docs/plans/handoff-protocol.md` |
| Rotation & engines | `docs/plans/rotation-and-engines.md` |
| Data model | `docs/plans/data-model.md` |
| Phase protocols | `docs/plans/phase-protocols.md` |
| Implementation plan | `docs/plans/implementation-plan.md` |
| ADRs | `docs/architecture/decisions/` (124 ADRs: 0001–0124) |
| User-facing docs | `README.md` Quickstart, `docs/guides/` |
| Expansion runbooks | `docs/runbooks/expansion/` (22 runbooks, `00-master-plan.md` first) |
| Contribution workflow, hooks, branch flow, PR expectations | `CONTRIBUTING.md` |
| Security policy and disclosure | `SECURITY.md` |

When a skill or procedure changes, update the Claude, Cursor, Codex and Antigravity
trees in the same PR.

<!-- vibey:begin -->
This section is generated by vibey. Do not edit inside these markers --
changes here are overwritten on the next provisioning run.

## Non-negotiables

- None

## Skill plugins

none

## Full context

See .vibey/context/ for the accepted spec, acceptance criteria, NFRs, decisions, and open items.
<!-- vibey:end -->

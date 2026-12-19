# vibey Optimization Program: What Is Left

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Each sub-plan is written in full with superpowers:writing-plans right before it starts, and lands as its own PRs through the merge train. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Make vibey measurably better (quality first, performance second), make its CI cheaper and faster, finish the workstreams under way (security audit, sovereign failover-model study, Krypton chat, Feynman docs), and let a driver LLM fully drive vibey through ACP.

**BLUF:** SP-ACP and SP-LOOPS phases 1 to 6 are merged. SP0 to SP11 are mostly untouched: about a dozen items landed (table below) and the rest is open. The next work is the cheap first step of each sub-plan, in the order under "Left". The checkboxes in the older sub-plan files are all unticked even where the work landed; trust this file and the code, not those boxes.

**Status as of:** 2026-12-18, `origin/develop` at `9b60994d2` (#1989). The first scan was 2026-11-10 at `010ebc70`; the previous rewrite of this file was 2026-11-20 at `903bfbde2` (#1931). Live-forge facts (rulesets, workflows, releases, Dependabot) are from read-only `gh` calls made during the 2026-12-18 scan and are not re-checked here.

**Architecture and stack:** A master plan of sub-plans. Every change follows CDD (SDD for intent, TDD for checks, converge against the tracked repository) and the CLAUDE.md non-negotiables. Python 3.12+ uv workspace (asyncpg, PostgreSQL 14 to 18, Starlette hub, Textual TUI), Ollama and llama.cpp, TypeScript (`@vibey/core`, the Expo app, the VS Code extension), a C/GTK4 desktop built with meson, GitHub Actions on a public repository on the Free plan.

## Landed

Verified against `origin/develop`. Nothing in this table is repeated below.

| Item | PR or evidence |
|---|---|
| SP0 events tail by byte offset, bounded telemetry buffers, smaller sdist, loud failed-publish | #1869, `tests/meta/test_release_failure_is_loud.py` |
| SP0 CI cost baseline script and committed baseline | #1869, `scripts/ci_cost_baseline.py`, `docs/architecture/evidence/ci-cost-baseline-20261110T192053Z.json` |
| SP0 develop publishing confirmed | Release runs on develop `9864f698c` and `17155db6d`: "Publish to TestPyPI" and "Verify the TestPyPI artifact" succeeded (scan, 2026-12-18). Newer runs were still in progress. |
| Merge path: no admin bypass declared, `CI result` required, `code_coverage` rule dropped | #1911, #1897 |
| SP1-A, SP1-B, SP1-C: `ci-result`, `lint` first, `plan` job, small PR matrix, nightly, job time limits, pinned actions, bases and hooks, actionlint and zizmor ratchet | #1872, #1874, #1879, #1914, #1918 to #1930 |
| CI-E strict docs build on pull requests | #1931 |
| Release binaries: Android job fixed and binaries attached to `vibey-v0.4.0` | `gh release view vibey-v0.4.0` lists `krypton-android-0.4.0.apk` and `krypton-ios-0.4.0.ipa` beside the desktop, web, `.vsix` and wheel assets (verified 2026-12-18) |
| SP2-A query budgets, contracts, state machines, censuses | #1881, #1882, #1884, #1885, #1886, #1891 |
| SP2 hygiene: the 21 assertion-free tests | #1885; `tests/meta/assertion_free_tests.toml` has no entries, enforced by `tests/meta/test_tests_assert_something.py` |
| SP4-A and SP4-B: scripts, storm tools and three tenants under mypy strict, with a census | #1892, #1893, #1894, #1896 |
| Pre-1.0 versioning (`[version] max_major = 0`) and the 0.4.0 release | #1898, #1899, #1909 |
| Paper release counts from a tracked ledger | #1913 |
| SP5 architecture review written into the plan | #1895, #1917 |
| SP-ACP Tasks 1 to 10, 9b, 9c, 9d | #1936 to #1946, #1948, #1949, #1953 |
| SP-ACP Task 11a security sweep | #1956 |
| SP-ACP Task 11b UX and cleanup nits | #1958 (11b-i), #1962 (11b-ii) |
| SP-ACP engine sessions through the hub, per-session web-only principal | #1979, ADR-0106 |
| Canon sub-doctrine 12.q (merged by the operator) | #1944 |
| SP-LOOPS Phase 1 descriptors tell the truth | #1957 |
| SP-LOOPS Phase 2 bundle, marketplace reader, lock, resolver, `vibey loops` commands | #1959, #1963, #1964 |
| SP-LOOPS Phase 3 run input set (all but Task 7), 3c store, doctor, handoff, 157-plugin marketplace | #1966, #1968, #1970, ADR-0104, ADR-0105 |
| SP-LOOPS Phase 4 claudeloop and claudeloop-local apply the snapshot | #1972 |
| SP-LOOPS Phase 5 local runner applies the snapshot | #1974 |
| SP-LOOPS Phase 6 per-session web-only principal | #1979, ADR-0106 |
| SP11 first slice: README, guides and runbooks rewritten (81 files), `docs/style-guide.md` | #1980 |
| Claude Code CLI is the default engine; local engines opt-in; `gptossloop` is the failover (status still proposed) | #1987, #1988, ADR-0107 |
| Merge queue removed from the declared config | #1989 |

## Global Constraints

- Quality is never traded for speed unless the task says why. A performance change ships with proof that behaviour is identical (the existing suite plus a test of the changed path), a deterministic measure where one exists (query count, syscall count, import time, memory after N jobs), and wall-clock before and after numbers taken only on a quiet host.
- Non-negotiables (CLAUDE.md): domain purity, an append-only ledger, credits exhausted is not a rate limit, jobs are idempotent under replay, a worker never blocks on a human, new and changed classes get an interface, TypeScript only, everything-as-code and configurable, dogfood the family (reuse first, and write a capability-gap reason at any site that cannot).
- 100% branch coverage on `domain/`, `application/`, `infrastructure/` and `cli/`.
- Every structural rule gets a **ratchet**: a `tests/meta` census whose baseline is a TOML number that may only fall.
- Required checks change only through `.vibey-gh.toml` and its reconciler. A rendered workflow changes at its template (`src/vibey_tools/gh/vibey_gh/templates/workflows/`).
- `ci.yml` has a single owner: every change to it is queued into SP1.
- Migrations are only ever added, never edited.
- Governance canon changes go in a separate PR that the operator merges.
- Work lives in the storm home. Draft PRs are pushed every 30 to 45 minutes. Commits use Conventional Commits. `git commit` and `git push` run in the foreground.
- No model tests run until SP9, and then only on a quiet host.

## Review Focus

1. A narrowed ledger read returns exactly what the full read plus the Python filter did, including across a superseding correction event (SP7).
2. A rounded `num_ctx` never truncates a prompt that the unrounded value would have fit (SP9).
3. A per-test database reset leaves no state behind: sequences, advisory locks, LISTEN channels, rows. That holds after a failed test too, and an application role can never use the owner's TRUNCATE bypass (SP7).
4. Over ACP, every prompt ends with exactly one stop reason, cancel always resolves pending permission requests, and a spend gate is never offered to the agent.
5. `ci-result` still fails when any job fails, is cancelled, or the `plan` job fails, after CI-A drops the five older required checks (SP1).

## Left

Ordered as the 2026-12-18 scan recommends for a fresh session. Hot files keep a fixed order: `src/vibey/infrastructure/hub/app.py` is SP5 split, then SP8, then SP10; `src/vibey/cli/main.py` is the SP5 split, then SP8 (P12); `ollama_chat.py`, `fit.py` and `slots.py` are SP6 (canonical client), then SP9.

### 0. Wave 1 (decided 2026-12-18, not yet landed)

- [ ] Docs truth and the VS Code default engine (ADR-0107) land first. The release is cut after this wave, not before (Decision 4 below).
- [ ] Automatic code review works again, so the operator never reviews code (Decision 5). Tracked outside this plan; a local `vibey-gh approver-run` is being built.

### 1. First, cheap, avoids losing work

- [ ] **Rescue the model-study commits.** Four commits (`5c2db8d4c`, `c1c298c78`, `77c5d7a09`, `04ea47e6d`: model-quality harness, 30 tasks, Ollama create API fix) exist only on the local coordinator branch `claude/krypton-model-docs-plan-d86642`. They are not ancestors of develop and are on no remote branch. #1866 already carries a harness and 30 task directories, so they may be a rework: compare, then push or discard. (From the scan; not re-checked in this worktree.)
- [ ] **Reconcile the live rulesets.** `.vibey-gh.toml` declares no bypass actors and no merge queue (#1911, #1989). The live `vibey-gh: develop` ruleset (id 24063170) still had the `merge_queue` rule, 4 bypass actors and 7 required checks at the scan. The `Ruleset drift` workflow is among the 17 disabled workflows, so nothing alerts. Operator-run: `vibey-gh rulesets`.

### 2. SP0 leftovers

- [ ] **Telemetry (Decision: real OpenTelemetry through `vibey_bootstrap.tracing`, OTLP off unless a collector is set).** `src/vibey/bootstrap.py` still builds `TelemetryTracer`; `src/vibey/infrastructure/otel.py` is the hand-rolled in-memory tracer, and nothing in `src/vibey` imports `vibey_bootstrap.tracing`. Test: worker memory stays bounded after N jobs, and nothing is exported while the exporter is unset.
- [ ] **Disabled workflows.** 17 stay off by ruling; `Release binaries` is enabled. Record a reason for each in `docs/architecture/evidence/ci-workflow-state-2026-11-10.md`, which still says "unknown, operator to say" on every row. The operator supplies the reasons; do not infer them. `Merge train`, `Promote`, `PR evaluate` and `Ruleset drift` are disabled although CLAUDE.md describes `vibey-gh merge-train` and `promote` as the merge path; they run by hand.
- [ ] **Hollow floors.** codexloop `infrastructure/appserver/gateway.py` still has 25 `pragma: no cover` (counted in this worktree): test each path or record why it is unreachable. The `vibey_bootstrap` floor is measured by line (`branch = true` is absent from its coverage config and the CI row has no `--cov-branch`): make it branch, then fill the new misses.
- [ ] **`vibey-gh ci-cost`.** The baseline exists as a script only. The command lands in CI-L.

### 3. SP1 CI pipeline (sole owner of `ci.yml`), in this order

- [ ] **CI-A remainder.** Drop the five older required checks that `CI result` covers (`gates`, `Lint and static gates`, `No-loss property suite (10,000 examples)`, both `VS Code extension` jobs), keeping `No skip markers` and `CI result`. Edit the list in `.vibey-gh.toml` (it still holds all seven), then `vibey-gh rulesets`. Add a probe that a deliberately broken `plan` job still fails `CI result` (Review Focus 5). Do this before CI-H, which renames jobs.
- [ ] **CI-D Locked tenant installs.** Only the zizmor job uses `uv export --frozen --require-hashes`; tenant rows still `pip install -e`. Needs its own plan. Move them to locked installs, with a nightly latest-dependency canary and a lowest-direct run at promotion (operator default).
- [ ] **CI-H Shard the root suite three ways.** Upload `.coverage.*` artifacts; one combine job computes all four floors. Run the vibey-gh suite with `-n auto` once git-fixture isolation is proven.
- [ ] **CI-I Image built once.** Native arm64 on `ubuntu-24.04-arm` instead of QEMU; cluster-smoke loads the amd64 artifact; attach and attest a CycloneDX SBOM.
- [ ] **CI-K De-duplicate.** `vibey-gh advisory-check` runs in four jobs; the `.vsix` is built in both the Ubuntu and macOS jobs; `provenance.yml` still triggers on every push (narrow it in its template).
- [ ] **CI-G One promotion run per attempt.** `vibey-gh promote` opens the PR only when it is ready (template `promote-to-main.yml`, `promote.py`). The `Promote` workflow is currently disabled.
- [ ] **CI-J Caches, remainder.** uv, npm and Docker gha caches exist. Add pip, Homebrew, ccache, prebuilt Arch and Fedora toolchain images, mypy, Tectonic.
- [ ] **CI-L Re-measure.** Add `vibey-gh ci-cost` and compare with the SP0 baseline: at least 70% fewer job-minutes per week, at least 85% fewer macOS minutes, PR wall p50 under 9 minutes. Run last.

### 4. SP3 quick wins (unattended, in parallel with 3)

- [ ] **Compiled-in personal email.** `clients/desktop/src/app/kr-chat-page.c:634` and `clients/app/src/screens/settings.tsx:62` (also SP10 A3).
- [ ] **Spend-gate parity.** `SPEND_GATE_KINDS` in `src/vibey/domain/hub_scope.py` has five kinds; the VS Code extension (`clients/vscode/src/extension/chat-view-provider.ts`, `panel.ts`, `trees.ts`) checks only `budget_exhausted`.
- [ ] **Durable gates.** A `tests/meta` scan for secrets and personal data over tracked text, with a provenance-header exemption (it will flag the email above first); bandit on `vibey_gh`, runners-common, `vibey_skills`, `scripts/` and the storm tools.
- [ ] **Consolidate the redactors, then harden.** About nine redactors (`ledger/redact.py`, `engines/wire_log.py`, `logging.py`, `domain/publication_policy.py`, `vibey_gh/announce.py`, `vibey_bootstrap/alerts/render.py`, and others) merge into one masking module (`vibey_bootstrap/logging/masking.py` is the candidate), with the SP2-A round-trip property. Harden after consolidating, or it is done nine times:
  - modern key shapes: `DEFAULT_SHAPES` in `redact.py` lacks `gho_`, `ghs_`, `github_pat_`, `ASIA`, lowercase `bearer`, and `sk-ant-` is probably not caught (no match for those strings in the file)
  - a wire-log Bearer token split across chunks
  - `RecursionError` on very deep nesting
  - scan-and-rotate old ledger rows that may hold redaction fragments, as a new superseding event, never an update
- [ ] **Claude Security scan.** Run "scan codebase" on the whole repository and seed the threat model (compiled-in email, spend-gate mismatch, hub auth and the agent principal, the `ChildEnvironment` allow-list, unlocked installs, release signing, the ACP stdio surface). The report stays on disk, so no record of a run is expected in the repository; ask the operator. Triage with the operator; Dependabot alerts were 8 at the scan (#1986 cleared filelock).

### 5. SP2 remainder

- [ ] **SP2-B Hub contract.** `docs/reference/hub-api.json` and `.md` exist, but: no generated TypeScript types, no meta test that references the document, `clients/app/src/core/hub-client.ts` still duplicates `packages/vibey-core/src/transport.ts`, no `application/problem+json` in `src/vibey`, and `transport.ts` still maps 409 to one three-meaning string. Use `scripts/error_catalog.py` for stable `type` codes. Verify: the contract meta test goes red on an undeclared route; the generated types regenerate with no diff.
- [ ] **SP2-C Promotion and nightly tiers.** Mutation testing (mutmut) with a ratchet on survivors, Schemathesis (needs SP2-B), libFuzzer on `kr-hub-client.c` and `kr-pairing.c`, SIGKILL chaos against Postgres, randomised test order, a reproducible-wheel check. None is in `pyproject.toml` or the workflows.
- [ ] **Issue #1883.** A float in jsonb breaks `LedgerChain.verify`. One strict xfail remains: `tests/contracts/test_ledger_repository_contract.py:283` (the plan said three). The ledger is append-only, so old rows must still verify; remove the xfail in the fix PR.
- [ ] **Hygiene.** Real sleeps become injected clocks: `tests/meta/real_sleeps.toml` has 22 entries (was 23); the count may only fall.

### 6. SP4 remainder

- [ ] **Suppression census.** A `type: ignore`, `noqa`, `no cover`, `nosec` or broad `except Exception` needs a reason on the same line or the one before; re-count first (the 2026-11-10 baseline was 162, 50, 71, 39); the baseline ratchets.
- [ ] **RUF100 and `Any`.** `pyproject.toml` selects `E,F,I,UP,B,SIM`; add RUF100 and ratchet `Any`.
- [ ] **Floors.** A fifth gate for `src/vibey/bootstrap.py`; a floor for `tui/` or a re-justified exemption (ADR-0023); claudeloop's own `bootstrap.py`; every layer of runners-common (the row covers four).
- [ ] **`.importlinter`.** The `interfaces` coverage is hand-listed (57 `interfaces` directories under `src`); add a meta test that derives the list.
- [ ] **TypeScript strictness.** A shared base tsconfig with `exactOptionalPropertyTypes` (ADR-0088 claims it; no tsconfig sets it); `noUnused*`, `noImplicitReturns`, `noFallthroughCasesInSwitch` for `clients/app`; review the `as unknown as` casts.
- [ ] **C warnings.** `clients/desktop/meson.build` still passes `-Wno-unused-parameter -Wno-missing-field-initializers`; add `-Wconversion`, `-Wnull-dereference`, `-Wvla`.
- [ ] **Stale facts in all four agent trees,** in one PR: the architecture skill's counts, the `ci.yml` tenant-matrix comment, dead `vibey-bootstrap` repository links (`vibey_bootstrap/__init__.py`, `bootstrap/docs/gen_pages.py`), the testing skill's `tests/unit/`, the quality-gates hook line. Re-verify each first.

### 7. SP5 dead code and structure (decision: plan defaults kept)

- [ ] **Orphaned modules.** All nine named modules still exist (checked in this worktree): `infrastructure/db/orm_models.py`, `orm.py`, `application/engine_failover.py`, `verdict_extraction.py`, `infrastructure/ledger/tier_manager.py` (and `tier_store.py`), `domain/command_guard.py`, `domain/media.py`, `infrastructure/aws/adapter.py`. The plan said about 18; recount with an import-graph script. Wire or delete after checking entry points and dynamic loading.
- [ ] **Dependencies.** `pyproject.toml` still has `sqlmodel`, `sqlalchemy[asyncio]`, `tomli-w` and a runtime `pyyaml`. Drop `tomli-w`, move `pyyaml` to dev, drop the ORM dependencies after the orm modules go.
- [ ] **Complexity ratchet** (C901, PLR091x): not started.
- [ ] **Splits.** `src/vibey/cli/main.py` is 3,089 lines (plan: 2,929). `src/vibey/infrastructure/hub/app.py` is 1,142 lines and `build` starts at line 393 (plan: 267). `src/vibey_tools/gh/vibey_gh/cli.py` is 3,161 lines. Each class over 500 lines gets a split note.
- [ ] **ADR-0016 census, architecture review, `scripts/architecture_rules.py`.** Not started. Rulings of 2026-11-15 (Decisions): value types exempt, folder and onion rules bind `src/vibey` first, private helpers may share a file with their single owner. Order: read-only review, the splits, the census gates, and the physical move last. Enforcement is one checker run by a pre-commit hook, the pre-push hook and the CI `lint` job.

### 8. SP6 family consolidation (before SP9 P7/P8 and SP10 A1)

- [ ] **One canonical Ollama client** in `vibey_runners.common`, dependency-free. Recounted in this worktree: `11434` appears in 42 `.py` files under `src` and `scripts` (the plan said 56). Known clients: root `ollama_models.py`, `ollama_chat.py`, `ollama_residency.py`; vibey_gh `fit.py`, `slots.py`, `local_review.py`; qwenloop `ollama_probe.py`, `inference.py`; claudeloop `doctor_env.py`; scripts `sovereign_probe.py`, `model_quality_study.py`. One default-URL key replaces the constants and the literal. `OllamaChatClient`'s public behaviour stays.
- [ ] **`MemoryProbe` gains GPU memory.** `common/infrastructure/memory_probe.py` has none. Route `vibey_gh/slots.py`, `scripts/minimum_specs.py`, `scripts/host_health.py` and `qwenloop/cli/app.py` through it.
- [ ] **Retry and backoff.** About ten `application/` modules hold hand-written loops (`build_*_handler.py`, `driver_failover.py`, `engine_selector.py`, `queue_reaper.py`, `worker.py`, and others). Some are selection loops, not retries: recount the genuine retries, then move them to `vibey_bootstrap.retry` or record the capability gap at the site. Depends on the SP0 telemetry decision landing.
- [ ] **Runner duplication.** The claude and codex runners share identical files (`forecast.py`, `handoff_marker.py`, `verbosity.py`, `git_savepoints.py`, and others; the plan's 1,862 lines over 72 paths need a recount). Move them into `vibey-runners-common`.
- [ ] **Hash chains.** Three exist; keep the domain one and record a reason for any other that stays.
- [ ] **Hard-coded values (12.c).** `claude-sonnet-5` is repeated in `vibey_gh/config.py` (8 times at the scan). `gpt-oss:20b` appears in 34 `.py` files under `src` and `scripts` (48 files of any type; the plan said 39). With ADR-0107 the default model depends on the engine: choose the single source (`domain/sovereign_model.py`) before the meta test that forbids the literal elsewhere. Also the repository slug in 15 files, literal timeouts, ad hoc `tomllib` loads, and `scripts/continuation_prompts.py` hand-parsing `.vibey-gh.toml`.

### 9. SP7 database (everything verified open; migrations run 0001 to 0023, so P14's blocker is cleared)

- [ ] **P1 Narrowed ledger reads.** `for_project(project_id, *, kinds, after_seq, cycle)` on the repository and its interface, over the `event_kind` index. `all_for_project` has 43 hits under `src` in this worktree (the plan said 47). `ledger_repository.py` still uses `SELECT *`. Review Focus 1.
- [ ] **P2 One round trip per append:** `append_event` returns `(seq, recorded_at)`.
- [ ] **P3 Statement-level NOTIFY** with the highest seq, in a new migration replacing the per-row trigger from `0019`. Tests: a multi-row transaction notifies once; a listener catches up after a dropped notification.
- [ ] **P4 Indexes.** Drop `event_project_seq` (duplicates the primary key); drop `event_payload_gin` only if `pg_stat_user_indexes` shows it unused and no code issues `@>`.
- [ ] **Ledger partitioning ADR.** Default: keep, revisit when size is measured; it is `RANGE (seq)` with only a DEFAULT partition today.
- [ ] **Vacuum, fillfactor and retention** for `job` and `event_seq`. Test: claim latency with 100k finished rows.
- [ ] **Pool and session settings.** `[database.pool]` keys (1..10 is hard-coded in `src/vibey/bootstrap.py`); `application_name`, `statement_timeout`, `idle_in_transaction_session_timeout` per role.
- [ ] **P14 Per-test reset without re-migrating.** The DB conftests still `DROP SCHEMA public CASCADE` and re-migrate. Replace with `TRUNCATE ... RESTART IDENTITY` and an owner-only append-only bypass; migration tests keep the drop path. Review Focus 3.

### 10. SP8 runtime and clients (after the SP5 split of `hub/app.py`)

- [ ] **P5 Lane feed.** Validate the requested path directly, cache discovery for a TTL declared in TOML, move the work to `asyncio.to_thread` (`lanes.py` has none), share the cache with `GET /lanes`, ratchet the syscall count per tick.
- [ ] **P6 Device registry cache** keyed on `(st_mtime_ns, st_ino)`; a revocation takes effect on the next request; one `ledger_after` page shared per project and seq.
- [ ] **P11 Writers.** Runner event files stay open and flush per event; the wire log flushes per message; the skills `index inspect` is memoised by manifest mtime.
- [ ] **P12 Lazy imports.** Re-measure first (the CLI took about 0.9 s on 2026-11-10 and has grown); add an import-time budget test in `tests/meta`; qwenloop imports `aio_pika` eagerly.
- [ ] **P13 Clients.** Expo chat (memoised entries, input in its own component, `FlatList`); desktop subscribes to `/projects/{id}/live` instead of polling. Merges into SP10 A2.
- [ ] **Developer loop.** Shared `MYPY_CACHE_DIR` per base branch; `pip-audit` on push only when `uv.lock` changed; `--durations=50`; keep the full pre-push suite.

### 11. SP9 failover-model study (quiet host only)

Scope changed 2026-12-18 (Decision 3): the study no longer gates a default model. It provides failover evidence only; ADR-0099 already names Heretic v2.

Done (#1866): the preregistration, `scripts/model_quality_study.py`, the 30-task corpus, a live screen of stock gpt-oss. The calibration ledger is kept outside the repository because it holds a hostname and a home path.

- [ ] Finish calibration to 10 trials on a quiet host.
- [ ] Candidate field: pull each candidate, read its licence, pull Heretic v2, screen. Then screening, confirmation, and Heretic v2 for the finalists.
- [ ] Outputs: an evidence file, a paper section through `paper_evidence.py`, a catalogue quality field, and one PR that fixes any drifted pins.
- [ ] Measurements gated on the quiet host: P7 (`num_ctx` buckets, only if reloads are observed; Review Focus 2), P8 (`keep_alive` in `slots.py`), P9 (llama-server `--parallel 1`, `--cache-reuse`, flash attention), P10 (chunked trimming, shipped only if solve rate does not drop).

### 12. SP10 Krypton chat and polish (reuses the ACP session engine and the SP6 client)

- [ ] **A1 One streaming chat contract backed by a model.** `POST /api/v1/chat/messages` (`src/vibey/infrastructure/hub/app.py`) is still the slash-command router. No streamed model-backed contract exists in `packages/vibey-core`. The slash router stays as the instant path; the model runs as the scoped `agent` principal and never answers a spend gate; amend ADR-0100 (still proposed) so names match the code; a parity test holds the C client to the contract.
- [ ] **A2 The pane on every surface** (desktop, app, VS Code, a Textual screen, the hub front door), with P13.
- [ ] **A3 Remove the fake UI.** The model chip shows the model actually serving; the hard-coded name and email go (see section 4); usage figures come from `vibey_budget`; dead controls are deleted; VS Code reads the gate's `requires_scope`.
- [ ] **A4 Beauty Bar.** Design tokens everywhere, the `custom.css` load order, BB-1 and BB-7, screenshots from the running apps.

### 13. SP11 docs and textbook (first slice landed in #1980)

- [ ] **C0 Foundations.** No `scripts/prose_lint.py`, no `tests/meta/test_prose_lint.py`, no canon bible for the Feynman and Daniel story, no generator fixes (`book.py`, `paper.py`, `release-surfaces.yml`).
- [ ] **C1 Rewrite, remaining batches.** Reference (three batches), ADRs (five groups, filenames kept), the paper (two batches), CONTRIBUTING, SECURITY, SUPPORT, tenant docs. Em dashes remain (U+2014): README 38 (was 61), `docs/reference/*.md` 102, ADRs 105 of about 107 files (scan counts).
- [ ] **Acceptance.** `properdocs build --strict`, `vibey-gh book` and `vibey-gh paper` build, and `book-print.html` contains zero U+2014 and U+2013. A sub-doctrine and ADR record the house style (canon PR, operator-merged).

### 14. SP-ACP and SP-LOOPS remainder

- [ ] **ACP follow-ups.** FU-5: Flatpak Zed, `CODEX_HOME` and `CLAUDE_CONFIG_DIR` paths in `vibey connect`. No hub route gives a project's newest ledger seq for O(1) attach. The VS Code extension and desktop app send the host token to loopback with no hub-lock check. `acp_bootstrap` tests still use fixed-spin waiting; the serve-lock crash window N2-1 is left open on purpose.
- [ ] **ACP `/input` intake (SP-LOOPS Phase 3 Task 7).** ACP embedded resources are still dropped unless the typed command is a free-text one (`src/vibey/application/acp/acp_prompt_turn.py`). Decision 1 below rules that the intake goes through a hub route. Build the route, the ACP side, `packages/vibey-core/src/catalogue.ts` with its drift test, and `tests/application/acp/test_acp_input_intake.py`; resource text never selects a command.
- [ ] **Phase 7 research bundle by default (half landed).** Landed: `DEFAULT_RESEARCH_PLUGINS = ("currency-research",)`, `DEFAULT_RESEARCH_SKILLS` (four skills, `research-weekly-pull-request` included per Decision 2) and `tests/meta/test_default_research_skills_match_the_plugin.py`, which fails when the declaration and the shipped plugin drift. Missing: DESIGN and REVIEW prompts that name the research skills (only BUILD implement receives the snapshot, so DESIGN and REVIEW need a capability path for one-shot providers first; that is a design decision, see the PR that landed the meta-test). Acceptance: a new install's DESIGN prompt names the research skills (prompt-golden test).
- [ ] **Phase 8 codexloop.** Blocked on the operator: verify what the real Codex supports for MCP and skills and for turning off its own web search, then record it. Until then codexloop keeps `mcp=None` and gets no hub search.
- [ ] **Decision 7 of the SP-LOOPS spec (rotation honours declared gaps).** Unbuilt: `EngineAffordances.full_access_gaps()` exists in `domain/engine.py` but nothing in the selector reads it. Needs a way to mark a job as requiring a capability and selector filtering. Verify with a selector test where codexloop is skipped for a job requiring MCP.
- [ ] **Evidence upgrade.** Descriptor evidence strings still say "unit-proven; real-run probe pending" (`src/vibey/infrastructure/engines/descriptors.py`). Run the real-run probes on a quiet host: `vibey inputs add` plus a BUILD, a clean-venv wheel install with a real SeaweedFS, claudeloop and claudeloop-local snapshot application, gptossloop and qwenloop against a real Ollama, a hub web search from a qwenloop and a claudeloop session.
- [ ] **ADR follow-ups with no plan.** Nothing removes an input or object (append-only, grows); two writers of the plan file; `[files] password` and `[blob] secret_key` still accept credentials in `vibey.toml`; a fetched page's `title` is empty through the hub; failover to a switched-off `gptossloop` is unverified (ADR-0107).
- [ ] **Stale text to fix.** The SP-ACP plan's Status block still says 11a is in progress and 11b not started; the SP-LOOPS spec header says "proposed" although the operator approved approach A on 2026-11-22; the plans call `gptossloop` the sovereign default (now opt-in); ADR-0104's "known gap" about a handoff-seeded run is fixed by #1970; the "153 vs 157" item is the tenant copy at `src/vibey_tools/skills/.claude-plugin/marketplace.json`, not a bug in the shipped marketplace.

## Decisions

Answered by the operator on 2026-12-18 (new; do not re-open):
1. **ACP `/input` intake goes through a hub route,** not a local write from `vibey acp`.
2. **`research-weekly-pull-request` joins the default research skill set.** The spec and the Phase 7 meta-test that pins the list follow.
3. **SP9 no longer gates a default model.** It provides failover evidence only; ADR-0099 already names Heretic v2.
4. **Release after Wave 1** (docs truth and the VS Code default engine), not now. Nothing has been released since `vibey-v0.4.0` (2026-11-15).
5. **Automatic code review is broken and must be fixed so the operator never reviews code.** Tracked separately; a local `vibey-gh approver-run` is being built.
6. **The Claude Code CLI is the default engine and `gptossloop` is the failover** (ADR-0107, #1987, #1988; the ADR is still `proposed`).
7. **The merge queue is removed** (#1989). This supersedes the 2026-11-10 ruling to enforce it; the live ruleset has not caught up (section 1 of Left).

Answered 2026-11-20 to 2026-11-23 (SP-ACP and SP-LOOPS):
- ACP is hand-rolled on a shared stdlib JSON-RPC peer; the official `agent-client-protocol` SDK is a dev-only conformance client.
- vibey installs and loads user-level launchd or systemd units (hub, worker, SearXNG) with `[acp] auto_bootstrap`, `auto_connect`, `auto_services` defaulting to true. Privileged steps go through `session/request_permission`. Spend gates and the deployment opt-in are never offered over ACP.
- The project's `vibey.toml` is untrusted: grants come only from the person's own configuration, and a project may only narrow. It cannot add marketplaces, plugins or MCP servers.
- Local SearXNG first; Brave is only a backup, never primary. vibey runs SearXNG (digest-pinned, loopback), served from the hub behind a `web` scope with an audit of every use.
- The shipped marketplace carries all 157 plugins (Phase 3c D3).

Answered 2026-11-15 and 2026-11-17:
- SP5 keeps its plan defaults: value types exempt, folder and onion rules bind `src/vibey` first, private helpers may share a file with their owner.
- Disabled workflows: only the necessary ones return; `Release binaries` is enabled and the other 17 stay off with a recorded reason.
- Action pins stay fresh by `vibey-gh pin-actions --refresh` run by hand plus a weekly `--check-stale` tracking issue, not a bot PR.

Answered 2026-11-10:
- Push to develop runs the core checks (`uv-lock`, `gates`, `noloss`) plus Release, with a nightly extended run skipped when the tip is unchanged (shipped, #1914).
- ADR-0016: value types are exempt, as an amendment plus a proposed 9.b wording that the operator ratifies by merging.
- Telemetry: real OpenTelemetry through `vibey_bootstrap.tracing`; OTLP off unless a collector is set.

Defaults taken, which the operator can override at any sub-plan:
- locked tenant installs, with a nightly latest-dependency canary and a lowest-direct run at promotion
- the ledger partitioning ADR keeps the partitioning until size is measured
- the full pre-push suite stays (quality first)
- third-party test tools (mutmut, Schemathesis, openapi-typescript) are adopted with a capability-gap reason written at each use

## Operator-owned

- Run `vibey-gh rulesets` to reconcile the live rulesets (bypass actors, merge queue, required checks).
- Say why each of the 17 workflows is disabled.
- TestPyPI cleanup (#1870) and the self-hosted-runner question.
- Canon PRs: the ADR-0016 amendment and 9.b value-type wording, the SP5 architecture sub-doctrine, the pre-1.0 sub-doctrine (the canon does not yet say the code stays pre-1.0), the house-style sub-doctrine, and the ADR-0105 8.b SeaweedFS amendment. ADR-0099, 0100, 0101, 0105 and 0107 are `proposed`; 12.m and 12.q are `proposed`.
- SP3 triage, and whether a Claude Security scan has been run.
- A quiet host for SP9 and for every real-run probe.
- ACP manual end to end from PR #1953 (Zed, clean account, real launchctl and systemctl), the opt-in real-container SearXNG test (`VIBEY_TEST_SEARXNG_CONTAINER=1 uv run pytest tests/infrastructure/searxng/test_searxng_real_container.py`) with the container-flag checks, and a real `/plugin marketplace add the-vibey-project/vibey`.
- SP-LOOPS Phase 8: verify what the real Codex supports.
- Open question from ADR-0107: should an opted-in local engine still outrank the paid default in BUILD selection, and is failover to a switched-off `gptossloop` eligible?

## Verification

- **Per sub-plan:** `uv run pytest` with the four 100% layer gates, plus each tenant's own suite; also `uv run vibey-gh corpus-index --check`, ruff, mypy, lint-imports, bandit and pip-audit.
- **Ratchets:** every new census test passes at its committed baseline. Lowering a baseline is an ordinary commit; raising one fails the build.
- **SP0 and SP1:** a test reproduces each bug and passes after its fix. `vibey-gh ci-cost` after CI-L meets the targets above. A deliberately broken `plan` job makes `ci-result` fail, and a docs-only PR merges with no pending checks.
- **SP2:** the contract census, Schemathesis and mutation survivors are recorded as the baseline.
- **SP7 and SP8:** query-count, syscall and import-time budgets pass. Suite time is measured before and after P14 on a quiet host.
- **SP9:** calibration is recorded, the ledger verifies, and `tests/meta/test_sovereign_model_agreement.py` passes.
- **SP10:** run each surface (desktop, web in the browser pane, iOS simulator, VS Code, TUI) and hold one streamed conversation that calls a tool, shows a gate and survives a restart.
- **SP11:** the acceptance in section 13.

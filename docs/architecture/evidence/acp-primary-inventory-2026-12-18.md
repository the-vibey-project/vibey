# Inventory: retiring the three krypton clients, making ACP the primary interface

**Cutoff:** `origin/develop` @ `9b60994d2`, read 2026-12-18 (23:30 EST). Read-only: no repo file was
edited and no external service was written to. GitHub release facts come from `gh release view`
the same day. PyPI, TestPyPI and Open VSX were NOT queried (listed under Unknown).

## 0. Corrections to the brief (verified against the tree)

1. **Only the two VS Code jobs are required checks.** `.vibey-gh.toml` `[rulesets.integration]` and
   `[rulesets.release]` list `VS Code extension (ubuntu-latest)` and `(macos-latest)`. `desktop`,
   `app`, `krypton-app` and `vibey-core` are NOT required; they are only aggregated by the `CI result`
   job (`ci.yml` `ci-result`, which fails if any job fails or never ran). `[rulesets.integration]`
   also still talks about a merge queue in comments; #1989 removed it.
2. **The `/input` hub route does not exist yet.** `src/vibey/infrastructure/hub/app.py` has no
   `/input` route. Run inputs exist only as the CLI `vibey inputs add|list` (ADR-0104/0105), which
   writes to the person's own state folder, not through the hub.
3. **"use vibey to build me X" does NOT start a project over ACP today.** `acp_prompt_turn.py`
   sends the text to `POST /api/v1/chat/messages`; `HubChat._parse_natural`
   (`domain/hub_chat.py:496`) recognises only fixed phrases (help, projects, gates, status, budget,
   queue, pause, start...) and otherwise falls to `status`/`projects`. A project starts only on
   `/new <name> <text>` or `/ask <text>` (`_parse_new_slash`). Over MCP the host LLM may pick
   `vibey_start_project` on its own from the tool description, but that is the host's guess, not a
   contract, and the tool takes only `name` + `intake` (<= 8,000 chars).
3b. **"VS Code" in the canon is mostly NOT the extension.** `doctrines.md` lines ~167-237 name VS
   Code as the default *IDE for paid loops* (an engine surface). Those must be left alone.

## 1. What each client is

| Client | Path | Files @ develop | Stack | Version |
|---|---|---|---|---|
| krypton desktop | `clients/desktop` | 91 | C17, GTK4, libadwaita, Meson; Flatpak/Arch/Fedora/Ubuntu packaging, macOS `.dmg` | 0.4.0 |
| krypton for VS Code | `clients/vscode` | 84 | TypeScript; publisher id `the-vibey-project.krypton`; Open VSX | 0.4.0 |
| krypton app (mobile + web) | `clients/app` | 90 | Expo / React Native / TS; Android APK, iOS IPA, web bundle | - |
| `krypton-app` PyPI launcher | `clients/krypton-app` | ~11 | Python launcher (`krypton` CLI) that starts the apps | 0.4.0 |
| `@vibey/core` | `packages/vibey-core` | 82 | TS, `"private": true` (never on npm); consumed only by `clients/vscode` and `clients/app` | 0.4.0 |

`clients/` totals 276 tracked files. The root `package.json` is the npm workspace
(`packages/vibey-core`, `clients/vscode`); `clients/app` has its own lockfile.
`@vibey/core` is not used by ACP or MCP (both are Python, stdlib JSON-RPC), so it can go with the last
client.

## 2. What each client is wired into

### 2.1 CI (`.github/workflows/ci.yml`, `.github/ci-areas.toml`)
- Jobs: `krypton-app` (l.862), `vibey-core` (891), `app` (935), `vscode-extension-ubuntu` (977),
  `vscode-extension-macos` (1037), `desktop` (1093: Ubuntu, Arch, Fedora and macOS cells; macOS also
  bundles the `.dmg`). All feed `ci-result`.
- `ci-areas.toml`: areas `vscode`, `app`, `krypton_app`, `desktop`; job-to-area map lines ~143-148;
  `tests/cli/golden/vibey-loops.json` is a python-tree file the desktop Meson tests read.
- `.vibey-gh.toml`: `[rulesets.*] required_checks` (VS Code x2, both rulesets); `[version] code_paths`
  includes `clients/` (so a client-only change is releasable, and so is any removal PR); npm audit
  covers `clients/app`; `[autonomy]/[workflows]` paths rows (`scripts-and-clients`, line ~919);
  CI-failure classifier comment at ~358 names the two VS Code jobs.
- Test pins that read client state: `tests/meta/test_clients_have_ci.py`,
  `test_client_scope_lists.py`, `test_krypton_linux_flavors.py`, `test_release_binaries.py`,
  `test_design_tokens_generated.py`, `test_ultra_colour_matches_tokens.py`,
  `test_install_scripts.py`, `test_ci_plan_job.py`, `test_ci_tiers_keep_every_row.py`,
  `test_ci_result_covers_every_job.py`, `test_workflow_artifacts.py`, `test_pre_1_0_versions.py`,
  `test_testpypi_installs.py`, `test_release_path_guards.py`, `test_every_python_file_is_gated.py`,
  `test_every_test_file_is_collected.py`, `test_no_volatile_work_paths.py`,
  `test_loops_golden_copies.py`; `tests/meta/{ci_job_limits,workflow_job_limits}.toml`,
  `ungated_python.toml`; `tests/scripts/test_{release_binaries,macos_app_bundle,minimum_specs,
  install_scripts,self_healer}.py`; `tests/cli/test_main.py`; gh tenant tests
  `test_ci_areas.py`, `test_automation_bootstrap.py`, `test_advisories.py`.

### 2.2 Release and publish workflows
- `release-binaries.yml`: desktop (Flatpak + Ubuntu x86_64/arm64, macOS `.dmg` ad-hoc signed), krypton
  app (web, Android APK, iOS IPA), `.vsix`, launcher wheels; plus the nightly `krypton-nightly`
  prerelease (ADR-0084). Driven by `scripts/release_binaries.py` + `.toml`.
- `krypton-app.yml`: builds and publishes `krypton-app` (TestPyPI from develop, PyPI from main) on
  `clients/krypton-app/**`.
- `openvsx.yml`: publishes the `.vsix` to Open VSX after a green `Release` on main (`OVSX_PAT`).
- `github-release.yml`, `release-surfaces.yml`, `vibey-engine.yml` mention clients in comments and
  asset handling; `automation-bootstrap.yml` is rendered from `.vibey-gh.toml` (re-run
  `vibey-gh install` after the ruleset list changes).
- Already published (verified): GitHub Release `vibey-v0.4.0` (Latest, 2026-11-15) carries 20 assets
  including `krypton-android-0.4.0.apk`, `krypton-ios-0.4.0.ipa`, `krypton-desktop-0.4.0-*.flatpak/
  .tar.gz/.dmg` (aarch64, x86_64, macOS arm64) and `krypton-vscode-0.4.0.vsix`; a `krypton-nightly`
  pre-release exists (last 2026-10-07).

### 2.3 Install, scripts, design system
- `scripts/install.sh` `--with-krypton` (installs `krypton-app`), `scripts/uninstall-krypton.sh`,
  `scripts/macos_app_bundle.py|.toml`, `scripts/minimum_specs.py|.toml`, `scripts/generate_screenshots.py`,
  `scripts/design/identity.py`, `scripts/typescript_artifacts.toml`, `scripts/daily_lanes.toml`,
  `scripts/continuation_prompts.toml`, `scripts/backlog_expectations.json`.
- Design system: `design/` (tokens -> `dist/{c,css,gtk,icons,tex,ts}`, identity SVGs, contrast). Four
  of its outputs serve the clients; CSS/TeX/icons also serve the docs site and paper. Do NOT delete
  `design/` wholesale: the docs site (`docs-theme`, every tenant's `vibey.css`) consumes it.
- `deploy/docker`, `deploy/helm`: NO client references found (grep clean), so the images and chart
  are unaffected. `.dockerignore` mentions clients.

### 2.4 Hub: pairing, QR, mDNS, TLS (ADR-0071), notifications
- Built for remote device clients: `vibey hub pair|devices|revoke` (QR via the `hub` extra `segno`),
  `infrastructure/hub/{pairing,pairing_ledger,devices,tls,mdns}.py` (~640 lines),
  `domain/hub_pairing.py`, `[hub] lan = true`. ACP/MCP use the local `agent.token` and need none of it.
  Whether to keep it for remote/LAN hosts is an operator decision (see section 6).
- `infrastructure/hub/landing.py` serves the hub front door at `/` (a human web page). Keep or fold
  into the new front door; decision needed.
- `infrastructure/notify/desktop.py` is OS notifications, not krypton desktop: keep.

### 2.5 Docs, ADRs, canon, agent trees
- ~20 pages under `docs/guides` + `docs/reference` + README + `docs/index.md` mention krypton; named
  pages: `vscode-extension.md`, `downloads.md`, `gallery.md`, `install.md`, `drive-a-project.md`,
  `drive-from-an-llm.md`, `acp.md` ("answer it ... in a krypton app"), `reference/{cli,hub-api,
  system-requirements}.md`, `docs/design/*`, `docs/runbooks/expansion/{07-store-submissions,08-clients}.md`.
- ADRs that bind clients: 0059 (editor drives the loops), 0062 (Beauty Law), 0065 (vibey and krypton),
  0066 (one design system), 0067 (one TS core), 0069 (two packages), 0071 (pairing), 0073 (krypton
  desktop in C), 0084 (krypton nightly), 0098 (VS Code verification by a large model), 0100 (MCP +
  chat-first surfaces, proposes sub-doctrine 12.p), 0101 (ACP, proposes 12.q). Under CLAUDE.md the
  ADR text is history: the new ADR supersedes them; it does not edit them (except a Status line).
- Canon (`src/vibey_tools/gh/docs/doctrines.md`): **9.e** "vibey and krypton" (ratified; names the
  apps and interfaces), **12.k** Beauty Law (ratified; says "every client app, the VS Code
  extension ..." and a per-release gallery sign-off), proposed **12.p** (named in ADR-0100) and
  **12.q** (named in ADR-0101). Amending ratified rules needs the operator's merge (Article II.3).
- Agent trees (`.claude`, `.agents`, `.agent`, `.cursor`, and `src/vibey_tools/skills/plugins/vibey`):
  `vibey-releasing`, `vibey-quality-gates`, `vibey-chat-driver` mention clients. CLAUDE.md says all
  four trees change in the same PR. CLAUDE.md itself names clients in the release paragraph,
  `[version] code_paths`, and "the apps are `krypton-app`".

## 3. What ACP/MCP already provide

- `vibey acp` (ADR-0101): ACP v1 stdio agent, agent principal over the hub, scopes view/answer/run
  (`spend`, `bump`, `workflows` never), modes observe/drive, session persistence through the hub,
  user-level hub + worker service install, keep-alive, `vibey acp unload`. `vibey connect` registers
  claude-code, claude-desktop, codex, cursor, vscode, gemini-cli and zed. ACP guide: `docs/guides/acp.md`
  (Zed-focused, Feynman style).
- `vibey mcp` (ADR-0100): 14+ tools (`vibey_projects/status/gates/answer_gate/budget/queue/ledger/
  loops/lanes/doctor/start_project/start_work/pause_work/abandon_project` + `vibey_search/fetch`),
  `HOST_INSTRUCTIONS` binding the host model; the Claude plugin ships a `vibey-chat-driver` skill.
- Hub chat (`POST /api/v1/chat/messages`): deterministic `HubChat` planner, tool-call cards, gate
  cards with `requires_spend`.
- Gates: `AcpGatePrompter` offers answerable gates as ACP permission requests; spend gates
  (`SPEND_GATE_KINDS`, `hub_scope.py:185`) are never offered and are said as a message.

## 4. What the front door still needs (gaps)

| # | Gap | Evidence | Proposed fix |
|---|---|---|---|
| G1 | Natural-language entry: "use vibey to build me a pizza-ordering mobile app" must start intake | `_parse_natural` only fixed phrases; `/new` and `/ask` only | Add an `intake` intent: in ACP the agent *is* vibey, so any free text that is not a recognised command and no project is active becomes a `start_project` proposal (name derived, text as intake), *(as written 2026-12-18: confirmed once, "Start project `pizza-ordering`? yes/no", because starting a project queues paid work; as built, and ruled in ADR-0108's amendment, it starts at once)*. For MCP hosts: rewrite the `vibey_start_project` description and `HOST_INSTRUCTIONS`/skill so "use vibey to ..." maps to it, plus a `vibey_intake` read-only helper if needed. |
| G2 | `/input` hub route (operator decided 2026-12-18, hub route) | no route in `app.py`; inputs are CLI-only | New `POST/GET /api/v1/projects/{id}/inputs` (scope `run`/`view`) over the existing `RunInputsInterface` store (ADR-0104/0105), hash-addressed, size caps from `[inputs]`; MCP tool `vibey_add_input`; ACP attaches resources through it. Needs a decision on the exact route name (`/input` vs `/projects/{id}/inputs`). |
| G3 | DESIGN/REVIEW are interactive: gates must be answerable in chat | answerable gates work in ACP; MCP has `vibey_gates` + `vibey_answer_gate` | Test the whole DESIGN -> gate -> BUILD -> REVIEW conversation end to end through `vibey acp` and `vibey mcp` (the #1953 ACP E2E is still on the operator checklist). |
| G4 | Progress narration | `acp_live_feed.py` narrates ledger events in ACP; MCP has only polling `vibey_status/ledger` | Document and test; add a "what happened since I last asked" digest tool for MCP hosts. |
| G5 | Spend gates cannot be answered in chat, and the text sends people to "the desktop or mobile app" | `acp_live_feed.py:347`, `HOST_INSTRUCTIONS` rule 3, `acp.md` | Retarget to the one remaining human surface: `vibey answer <id>` / `vibey tui` on the host (or whichever the operator keeps). Also design a hand-off the chat can say verbatim (gate id, amount, the exact command). Without it, retiring the apps removes the only graphical spend answer. |
| G6 | Onboarding | `vibey connect` writes MCP/ACP config; `acp.md` is Zed-only | One page: "install vibey, run `vibey connect --yes`, say 'use vibey to build X'" for Claude Code, Claude Desktop, Codex, Cursor, VS Code (Copilot/agents), Zed, Gemini CLI. Tests: golden output per client. |
| G7 | No GUI, no phone | clients retired | Operator-level product call: pizza-ordering from a phone chat works only if a chat client runs on the phone and reaches the hub (needs ADR-0071 LAN pairing + TLS, or a remote MCP). Unknown if wanted; flagged in section 6. |

## 5. Retirement coupling map (what must change together)

1. **Ruleset first, not last.** The two VS Code check names are required on develop and main. If the
   job disappears before the ruleset is changed, every PR stays "waiting for status" forever. Order:
   operator runs `vibey-gh rulesets` with the names removed (declared in `.vibey-gh.toml`), THEN the
   removal PR merges. (A skipped required check passes; a missing one blocks. See memory:
   rulesets-auto-apply-chain.)
2. `ci-result` needs the job list updated in the same PR (`test_ci_result_covers_every_job`).
3. `release-binaries.yml`, `openvsx.yml`, `krypton-app.yml` and their guards
   (`test_release_binaries`, `test_workflow_artifacts`, `test_testpypi_installs`,
   `test_release_path_guards`) go with their client.
4. `[version] code_paths` loses `clients/` only after the last client is gone; every removal PR
   touches `clients/` and will derive a release (a pre-1.0 minor, `max_major = 0`).
5. `design/` outputs `dist/{c,gtk,ts}` and `scripts/design/` become dead after desktop/app/vscode go;
   keep css/tex/icons for the docs site and paper.
6. Canon edits (9.e, 12.k, proposed 12.p) are operator-ratified; PR (a) drafts them, never merges them.

## 6. Unknown / needs the operator

1. Whether anything is **currently published and consumed**: PyPI `krypton-app`, Open VSX
   `the-vibey-project.krypton`, the `krypton-nightly` release. Not queried. The GitHub 0.4.0 assets
   are confirmed; unpublishing them is operator-only.
2. Pairing/TLS/mDNS/QR (ADR-0071): keep for remote ACP/MCP over LAN, or retire with the apps?
3. Does "mobile" still matter through a phone chat client? (G7)
4. The human spend-answer surface after the apps go: CLI (`vibey answer`) and the TUI only?
5. Hub landing page `/`: keep as a status page?
6. Route name for the inputs endpoint (G2) and whether free-text intake requires a confirm step (G1).
   *Answered 2026-12-19: no confirm step; a free-text start is immediate and reversible (ADR-0108, amendment).*
7. `docs/runbooks/expansion/08-clients.md` and `07-store-submissions.md` (planned store work) become
   moot: mark as withdrawn or delete?
8. Local CI cost/time numbers: not measured here.

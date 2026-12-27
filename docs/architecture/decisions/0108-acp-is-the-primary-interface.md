# 0108 — ACP is the primary interface; the three krypton clients are retired

**Status:** accepted (ratified by the operator's merge of the change that carries this line, Article II.3; the Proposed canon section below stays proposed) · **Date:** 2026-12-18 ·
**Cites:** SD-01 v1.0; sub-doctrines 9.e, 12.c, 12.d, 12.e, 12.k, proposed 12.p/12.q · **Supersedes in part:**
ADR-0059, ADR-0062 (the client half), ADR-0065, ADR-0066 (the client outputs), ADR-0067, ADR-0069 (the `krypton-app`
half), ADR-0073, ADR-0084, ADR-0098; ADR-0071 and ADR-0100 section 4 as stated below ·
**Related:** ADR-0068, ADR-0100, ADR-0101, ADR-0104, ADR-0107 · **Evidence:** `develop` @ `9b60994d2`, read 2026-12-18
(`docs/architecture/evidence/acp-primary-inventory-2026-12-18.md`)

**Owes:** the canon change in the Proposed canon section below, a separate PR that only the operator's merge ratifies.
The advertised ADR count, the `properdocs.yml` nav entry and the `changelog.d/` fragment this record once owed are done.

## Context

ADR-0100 put the conversation in front of vibey two ways: a host LLM driving `vibey mcp`, and krypton's own chat
workspace on desktop, mobile, web and VS Code. ADR-0101 added `vibey acp`, so an editor's agent panel can be vibey
itself. The operator has now ruled that a person uses vibey **through an LLM chatbot or editor agent**, by saying
things like "use vibey to build me a mobile app for ordering pizza online", and that the three clients -- krypton
desktop (`clients/desktop`), krypton for VS Code (`clients/vscode`) and the krypton app (`clients/app`, with the
`krypton-app` launcher) -- are killed.

Three facts shape the change. (1) The clients are a second implementation of the chat the hosts already have: 276
files, six CI jobs, three release channels, and a design-system pipeline that exists to keep four skins consistent.
(2) The conversation cannot yet do what the clients did: a free-text request does not start a project (only `/new`
or `/ask` do), there is no input route on the hub, and a spend gate points people to "the desktop or mobile app".
(3) Two checks that gate every merge (`VS Code extension (ubuntu-latest|macos-latest)`) belong to a client that
will no longer exist.

## Decision

### 1. ACP and MCP are the primary interface
A person reaches vibey through an agent they already use: `vibey acp` in an ACP editor (Zed first) or `vibey mcp`
registered by `vibey connect` in Claude Code, Claude Desktop, Codex, Cursor, VS Code, Gemini CLI. The way in is a
sentence: "use vibey to build me ...". The CLI and the hub's web landing stay as the operator's console.

### 2. The front door is part of the decision, and lands first
No client is removed until the conversation can: start a project from free text (at once, with no confirmation turn:
the start is reversible with `/abandon`, and DESIGN's questions are where the person confirms what is built; amended
2026-12-19, see below); attach inputs through a hub route (the operator's 2026-12-18 choice: the intake input is a hub
route, over the existing store of ADR-0104/0105, not a new transport); answer every non-spending gate; narrate
progress; and, for a spend gate, hand the person the exact command to run on the host. Hand-rolled stdlib JSON-RPC
stays (the operator's decision).

### 3. Spend stays with the person, and the answer surface is stated
The agent principal never holds `spend` (ADR-0100, unchanged). Every message that names "the desktop or mobile app"
names the host command (`vibey answer <gate-id>`) instead.

### 4. The three clients, `krypton-app` and `@vibey/core` are retired, one reviewed PR each
Order: front door; VS Code (the only required checks); desktop; mobile app + launcher; `@vibey/core` and the
design outputs only they used; final sweep of `clients/` from `[version] code_paths`.
`@vibey/core` is private and consumed only by the retired clients, so it goes with the last of them.

### 5. Irreversible and outward-facing steps are the operator's, listed once
(a) Removing the two VS Code names from the rulesets (`uv run vibey-gh rulesets`); (b) deprecating or yanking
anything already published (Open VSX `the-vibey-project.krypton`, PyPI/TestPyPI `krypton-app`, the
`krypton-nightly` release); (c) deleting the human-facing assets of GitHub Release `vibey-v0.4.0` (APK, IPA, DMG,
Flatpaks, tarballs, `.vsix`); (d) ratifying the canon. Nothing here does any of them. History keeps the code
(`git`), and the retired releases stay downloadable until (c) is answered.

### 6. What is kept, on purpose
Hub pairing, TLS, mDNS and QR (ADR-0071) stay until the operator decides otherwise: a remote chat client may need
them, and removing them is not required to retire the clients. `design/` keeps its CSS/TeX/icon outputs for the
documentation site and the paper. OS notifications (`infrastructure/notify/desktop.py`) are not krypton desktop.
"VS Code" as the default IDE for paid loops (canon 8.x) is an engine and is unchanged.

## Consequences

- One interface to keep beautiful and correct: the conversation. The Beauty Bar's per-release gallery sign-off no
  longer has a gallery of apps.
- A person without a chat client (no GUI, no phone) cannot use vibey except through the CLI/TUI. Accepted by the
  operator's ruling; flagged in the inventory as G7.
- CI loses six jobs and two required checks; ruleset and workflow changes must land in the order of section 4.
- 9.e and 12.k are rewritten in the canon PR; proposed 12.p and 12.q are folded in or withdrawn by the operator.

## Proposed canon (for the operator's merge; not self-ratified)

- **12.k** amended: "every surface vibey puts before a person" stays; "every client app, the VS Code extension"
  becomes "the conversation vibey holds with a person in their agent, the documentation site, and every
  notification". The per-release gallery sign-off becomes a per-release transcript walkthrough of the front door.
- **9.e** amended: the people-facing interface is the person's own agent over ACP/MCP; `krypton-app` and the
  apps cease to be an interface.
- **12.p** (proposed in 0100): "the conversation is the control plane" is the principle this ADR makes the
  primary rule; its clause on "krypton's own chat workspace" is struck.

## Amendment, 2026-12-19: a free-text start is not confirmed first, and four steps stay on the host

Section 2 first promised "one confirmation" before a free-text start. It was built the other way (`HubChat`
`_parse_build_request`; `vibey_start_project`): "use vibey to build me ..." starts the project at once. A start is
reversible (`vibey_abandon_project`, `/abandon`, dry run first) and the first thing vibey does is ask design
questions, so no BUILD work runs before the person has answered them and accepted the design. No document, skill, instruction or tool
description promises a confirmation turn.

The end-to-end test of the front door (`tests/system/test_primary_interface_e2e.py`) found four places where the chat
cannot finish a project alone. None changes a scope; each is now said where the person and the agent read:

1. **A budget gate's answer covers one job.** Answering `budget_exhausted` with `{"max_dollars": N}` raises the cap
   for the parked job (`BuildImplementHandler._run`, ADR-0024: "a grant"); the project's stored cap is unchanged, so
   the next work item parks a new gate. The gate prompt, `vibey_digest`, the agent instructions and the guides now say
   so and name `vibey budget set PROJECT_ID --max-cycle-dollars N` (a `NEVER_FROM_THE_HUB` capability, `change_caps`)
   and `vibey answer GATE_ID --raw '{}'` to resume under it. The semantics are not changed: no ADR or test says a
   grant should raise the project cap, and doing so would let a gate answer change a cap that no hub scope may.
2. **DESIGN to BUILD acceptance is host-only.** `DesignAcceptanceService.accept` is a CLI command
   (`vibey design accept PROJECT_ID --no-visual`), not a gate, and it has no hub route. A chat route would be a new
   action that queues the paid BUILD phase and chooses the visual-design stage; whether the agent principal may hold
   it, and under which scope, is a design decision that this amendment does not take. `vibey_digest` names the command
   when a project is in DESIGN with no question open.
3. **DESIGN takes one chat turn per question, and the deployment choice is host-only over ACP.** Both are as designed
   and are now stated plainly with the exact command (`vibey answer GATE_ID --choice local_only` or `--choice deploy`).
   Over MCP the hub cannot tell the choice gate from another (ADR-0067); the agent instructions tell the agent that the
   choice is the person's.
4. **No confirmation turn**, as above.

## Amendment, 2026-12-19: the OS desktop notification channel is retired

Section 6 kept `infrastructure/notify/desktop.py` ("OS notifications are not krypton desktop"). The operator has since
ruled that, with the conversation as the one interface, the OS channel goes as well: a gate or a phase change reaches a
person in their agent's chat (the live feed `vibey acp` runs, ADR-0101) and in `vibey gates`, not as a pop-up the
worker raises on a machine that may have no desktop (a pod, a launchd job). This amends section 6 only.

**Removed.** `DesktopNotifier` and `DesktopNotifierInterface`, the `desktop` channel of `NotificationService` (and the
`"desktop"` key it reported), `[notifications] desktop`, `VIBEY_NOTIFICATION_ICON`, and qwenloop's own desktop
notifier. `has_channels()` is no longer true merely because a project enabled notifications; a project that is
`enabled` with no webhook, messaging, email or SMS channel is `no_channel` (silent, recorded, and said by
`vibey doctor`).

**Kept.** Signed webhooks, messaging (Matrix), email and SMS are unchanged. `[notifications]` now also reads the keys
the service already honoured in a project's stored config -- `messaging`, `email_to`, `sms_to` -- so the domain can tell
a project with a channel from one with none, and read what those channels reported.

**Compatibility.** A `desktop` key in a `vibey.toml` or in a project's stored config is read and ignored: the config
layer does not reject unknown `[notifications]` keys, so nothing fails and no deprecation machinery is added. The ledger
and the gate-notice store are append-only and untouched: old `GateNotified` rows whose `channels` carry
`{"desktop": true}` still read, because `channels` is stored as opaque JSON and no reader looks at that key. `qwenloop
run` still accepts `--desktop-notifications` / `--no-desktop-notifications` as a hidden, ignored option, so an older
script or the VS Code extension (until it is removed) is not broken by an unknown flag.

**Consequence.** A person with no agent connected is told by neither pop-up nor chat; they are told by a webhook,
messaging, email or SMS if they declared one, and otherwise `vibey gates` is the place to look. That is the same
position as before for every headless worker, now true everywhere.

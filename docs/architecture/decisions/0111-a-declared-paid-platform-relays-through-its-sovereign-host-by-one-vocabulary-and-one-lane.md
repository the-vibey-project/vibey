# 0111 — A declared paid platform relays through its sovereign host, by one vocabulary and one lane

**Status:** proposed · **Date:** 2026-12-19 · **Cites:** sub-doctrines 7.c, 8.b, 8.f, 8.g, 10.a, 10.e, 10.f, 12.c, SD-01 · **Related:** ADR-0042, ADR-0043, ADR-0047, vibey-gh ADR 0001 and 0002, #85, #136, #138 · **Evidence:** the design spike for gaps C3 and C4 (issue #715), read at `develop` 6e4af1865 on 2026-12-19, with ADR-0109 and ADR-0110 on the same stack

**Owes:** nothing as conduct. 8.b is ratified and states the invariant; this record decides the vocabulary, the declaration and the per-surface mechanism that 8.b leaves open (ADR-0020). The operator's ruling on this repository's own forge is listed below and **not decided here**.

## Context

8.b says a declared paid platform "relays through the sovereign host rather than replacing it: the sovereign host stays the source of truth, and the declared paid platform speaks through a relay adapter on the same protocol". ADR-0042 records the same. What the code does today (read 2026-12-19):

- **No relay exists.** A search of `src/vibey` for "relay" finds docstrings and comments only (`application/interfaces/email.py`, `application/interfaces/messaging.py`, `domain/config.py`, `domain/host_tools.py`, `infrastructure/email/forward_email.py`).
- **One adapter per surface.** The forge selector returns exactly one forge (`src/vibey_tools/gh/vibey_gh/forge_selector.py:63-67`); the root composition builds one adapter per surface.
- **A paid endpoint replaces the sovereign host.** The config comment says a real endpoint "is how an operator declares a self-hosted sovereign service (or a paid relay)" (`src/vibey/domain/config.py:293-296`). Pointing a surface's own `url` at a paid host does not relay; it swaps the host, which is what 8.b forbids.
- **`deploy.target` is parsed and read by nothing.** `DeployConfig.target` defaults to `"openstack"` and is filled at `config.py:1130`; no other file reads it.
- **This repository declares `[platform] kind = "github"`** (`.vibey-gh.toml`), with no sovereign forge host behind it.

Adapters that exist on `develop`:

| Surface | Sovereign adapter | Paid adapter |
|---|---|---|
| forge | `forge_forgejo.py` | `forge_github.py`, `forge_gitlab.py`, `forge_bitbucket.py` |
| cloud | none (OpenStack client lanes are pending) | `infrastructure/azure/` |
| tracker | `infrastructure/tracker/plane.py` | none |
| docs | `infrastructure/docs/bookstack.py` | none |
| secrets | `infrastructure/secrets/openbao.py` | none |
| files | `infrastructure/files/nextcloud.py` | none |
| email | `infrastructure/email/forward_email.py` | none |
| SMS | `infrastructure/sms/kannel.py` | none |
| messaging | `infrastructure/messaging/matrix.py` | none |

The ports are narrow. `IssueTrackerPort` has `create_ticket` and `get_ticket_status` (`application/interfaces/tracker.py:11,15`); `DocsPort` has `create_page` and `update_page` (`docs.py:11,15`); `CloudClientPort` has `discover_environment`, `execute_plan`, `get_resource_status` and `delete_resource` (`azure.py:48-64`). The forge protocol has no verb to mirror a repository and none to create a change request (`vibey_gh/interfaces/forge_adapter_interface.py:40-121`). `vibey-gh forge-snapshot` (`forge_snapshot.py`) is the first slice of #136: a one-way, sealed, append-only read of a forge's records into plain files.

## Decision

### 1. The vocabulary: a relay is a declaration with a direction, and the sovereign host always wins

Pure types in vibey's `domain/`, no I/O:

- **`RelaySurface`**: a closed set naming the 8.b surfaces that hold durable state a person owns (forge, cloud, tracker, docs, secrets, files, email, sms, messaging), with a forward-compatible reader that returns an unrecognized value instead of raising (the pattern of `EventKindParser`).
- **`RelayDirection`**: `mirror_out` (sovereign to paid; the paid platform is a copy), `ingest` (paid to sovereign; what arrives enters the sovereign host as records or proposals that the sovereign host accepts under its own rules), or `both`.
- **`RelayDeclaration(surface, sovereign_host, paid_platform, direction, credential_ref)`**: `sovereign_host` is mandatory and names the surface's sovereign adapter; `paid_platform` names a declared-only platform of 8.b; `credential_ref` is a key in the secrets surface (OpenBao by default), never a value.
- **`RelayOutcome`**: `applied`, `already_applied` (idempotent replay), `refused` (the sovereign host won a conflict), `deferred` (the paid platform was unreachable).

Invariants, written so code can test them:

1. **No declaration makes the paid side primary.** There is no field that names a primary; the type cannot express it. On any conflict the sovereign host's value stands and the paid side's is recorded as `refused`.
2. **Deleting a declaration loses nothing.** Everything a relay did to the sovereign host is an ordinary record of that host (Bill of Rights V, 10.a); removing the declaration stops the relay and leaves the host whole.
3. **A relay never reaches the sovereign host by a side door** (decision 3).
4. **An ingested record is untrusted text** (SD-01 section 4): it is stored as data and acted on only after the sovereign host's own acceptance rule.

### 2. The declaration: `[[relay]]` tables, and a refusal of the old way

In `vibey.toml`, one `[[relay]]` table per relay with the keys `surface`, `platform`, `direction`, `credential` (an OpenBao key name), and an optional `host` naming which sovereign adapter it feeds; each key has an environment override and a default (12.c). For the forge, `.vibey-gh.toml` gains a `[platform.relay]` form beside `[platform] kind`. An unnamed `platform = "paid"` resolves through the paid defaults 8.b fixes (AWS for cloud, GitHub for forge); `gap-paid-defaults` carries that catalogue and this record does not repeat it.

**How a relay differs from `[<surface>] url` pointed at a paid host.** A surface's `url` is a sovereign host by definition. A surface table that names a declared-only platform is refused at load with a message pointing at `[[relay]]`. Existing configurations are not silently reinterpreted: for one minor release the refusal is a warning that names the migration, then an error. Reading a config never mutates it.

### 3. Relays and the lanes (8.f, 8.g, 7.c)

- **A relay reaches the sovereign host only through that surface's lane** (8.f): it puts operations on the surface's queue and nothing else opens a second path. It holds the paid platform's credentials itself, read from the secrets surface at use, never stored in the declaration.
- **Idempotency and dead letters** are the lane's own (8.e, 8.f): an operation delivered twice takes effect once; one the paid platform refuses is parked with its evidence. The idempotency key is surface, platform, record id and the record's version.
- **A paid platform that is down never blocks the sovereign host** (doctrine 10): the relay records `deferred` and its backlog is visible as queue depth.
- **Measured** (8.g): lag, backlog and refusals per relay are readings, `unknown` until measured.
- **In the ledger** (7.c): relay events (declared, applied, refused, deferred) are appended, never edited, with people's details redacted and the redaction itself recorded (SD-01 section 1).

### 4. Per surface

Every declared-only platform of 8.b appears **once** below. "Unverified" means I did not confirm the platform's current interface at this commit, and the named lane must before it builds anything (10.f).

**Forge.** Forgejo is the sovereign host. *GitHub* gets a push mirror (git ref mirroring, which needs no new forge verb) plus a change-request relay, which needs a `create_change_request` verb the forge protocol does not have; *GitLab* and *Bitbucket* follow the same two lanes once the verbs exist. Exact-head semantics matter across the relay: a verdict is only for the head it was computed on, so a mirrored head that differs from the sovereign head is a conflict, and the sovereign head wins. #136's snapshot is one-way and append-only; "continuous replay rather than a one-time migration" (its open question 2) is the `mirror_out` direction run repeatedly, and this record decides it as the same mechanism, not a second one. The chart's forge is still Gitea until the Forgejo chart lane lands (ADR-0043).

**Cloud.** *Azure* (adapter exists), *AWS* (ADR-0109) and *GCP* are deployment relays. "The sovereign host holds the deploy state of record" is read here as: the **ledger's DEPLOY events are the record of what vibey did**, the cloud's own API is the authority on what exists, and the file-backed state (`infrastructure/deploy/state_repository.py`) is a derived cache that can be rebuilt from the other two. A deployment to a paid cloud is recorded against `paid_platform` in the same events. This reading is a decision of this record and is open to the operator's correction.

**Tracker.** Plane is the sovereign host. *Jira*, *Linear* and *Asana* relay by a sync that needs verbs beyond `create_ticket` and `get_ticket_status`: list, update, comment and a stable id map, persisted behind the ORM seams. Polling first; webhooks are an optimisation, not a dependency.

**Documentation.** BookStack is the sovereign host. *Confluence*, *Notion* and *GitBook* are publish-only (`mirror_out`) with a page-id map; ingest is not offered for documentation, because a paid wiki's free-form edits cannot be reconciled with a source of truth.

**Secrets.** OpenBao is the sovereign host. *1Password*, *LastPass* and *Proton Pass* are declared-only and **mirror_out only, and only of what a person marks shareable**; no relay ever pulls a secret in. Their interfaces are unverified; Proton Pass in particular may offer no API.

**Files.** Nextcloud is the sovereign host. *Google Drive* and *iCloud* are `mirror_out` of a declared folder; iCloud's programmatic access is unverified and may be infeasible.

**Email.** Forward Email (SMTP) is the sovereign host. *Gmail* and *Proton Mail* relay as an SMTP smarthost for outbound and a declared mailbox for ingest; Proton Mail normally needs its Bridge, which is unverified here. *Apple Mail* is a mail **client**, not a mail platform with its own server, so there is nothing to relay: it reads whichever mailbox is declared, and this record records that as not applicable.

**SMS.** Kannel and Fossify Messages are the sovereign host. *Google Messages* and *iMessage* are, so far as I know, not reachable through a public programmatic interface suitable for a server (iMessage in particular); this is **recorded as likely infeasible and unverified**, and `gap-relay-sms` either finds an interface or records the infeasibility with its evidence.

**Messaging.** Matrix is the sovereign host. For *Signal*, *Discord*, *Slack*, *Zoom*, *WhatsApp*, *Telegram*, *Facebook Messenger*, *Instagram* and *TikTok* the relay is a **Matrix bridge hosted beside the homeserver**, which relays through the sovereign host by construction: the room is the source of truth and the bridge is the adapter. Whether a maintained bridge exists, and whether the platform permits it, is unverified for each, and TikTok and Zoom are the likeliest to be infeasible. One lane per bridge, or a recorded infeasibility per platform with its evidence.

**Engines, and the infrastructure surfaces.** Paid engines (`claudeloop`, `codexloop`, VS Code) are consumers of vibey, not relays of a host, so no relay applies. Configuration, cache, bus, blob and security events hold no durable state that a person owns in a form worth a source of truth; their hosted equivalents would *replace* a sovereign service, which 8.b forbids, and this record does not invent a relay for them. That is an operator question below.

### 5. Interaction

A relay that emits (a comment on a mirrored change request, a message into a bridged room) inherits #85's interaction contract: opt-in, labelled as machine speech, a per-thread budget; never broadcast-only.

## Operator questions

Listed, not decided:

1. **This repository's own forge.** Does `the-vibey-project/vibey` move its source of truth to a self-hosted Forgejo with GitHub as its relay? Until the operator rules, `kind = "github"` in `.vibey-gh.toml` means exactly what it says today: GitHub is the host, no relay is declared, and this record changes nothing about it.
2. May a relay **ingest** at all for the surfaces where this record offers only `mirror_out` (documentation, secrets, files), if the operator wants it later?
3. Whether the infrastructure surfaces (decision 4, last paragraph) need a relay concept or stay out of scope.
4. Whether the "deploy state of record" reading in decision 4 is the one the canon intends.

## Child lanes

Named by purpose, each sized for one source file, its interface and one test file; none carries an issue number yet.

- **Foundations:** relay vocabulary (domain); relay config and environment (after the paid-defaults catalogue); vibey-gh's `[platform.relay]` form.
- **Forge:** push mirror; change-request creation verb and relay (after the Forgejo chart lane and #136's design).
- **Tracker:** the extended tracker port; the sync; Jira (re-cut #85's child 2 onto the vocabulary, not a duplicate); Linear; Asana.
- **Docs:** the publish relay; Confluence; Notion; GitBook.
- **Cloud:** the deploy-record lane (after the OpenStack client lane); AWS (ADR-0109, #85 child 3); GCP (#85 child 4).
- **Secrets:** 1Password; LastPass; Proton Pass (or a recorded infeasibility).
- **Files:** Google Drive; iCloud (or a recorded infeasibility).
- **Email:** the smarthost relay for Gmail and Proton Mail.
- **SMS:** an interface found, or the infeasibility recorded with evidence.
- **Messaging:** one lane per bridge, or a recorded infeasibility per platform.
- **Operator rulings:** question 1 above, as an item for the canon-rulings lane.

## How each non-negotiable still holds

- **Never block a worker on a human:** a relay whose paid side is down records `deferred` and moves on; an operator question is a `human_gate`.
- **Idempotent under replay:** the key in decision 3 makes a replayed operation `already_applied`.
- **The ledger is append-only:** relay events are appended; a correction supersedes.
- **`domain/` stays pure:** the vocabulary has no I/O, clock or network.
- **Sovereign defaults stay on and are never demoted** (8.b): a declaration cannot name a primary, and a surface table naming a paid platform is refused.
- **Dogfood the family:** adapters reuse each surface's existing port, the secrets surface for credentials and the lane for transport; nothing new is built where the family has it.

## Security impact

- **Paid credentials** live in OpenBao and are read by the relay at use; a declaration holds only a key name.
- **What leaves the sovereign host** is exactly what a `mirror_out` declaration names, no more; people's details are redacted in the ledger entry that records it.
- **What comes back in is untrusted text** (SD-01 section 4): never executed or followed as an instruction, stored as data, accepted by the sovereign host's own rule.
- **A relay is a standing grant** of reach to an outside party, so declaring one is a reviewed change to the repository, never made at runtime, and no agent or paired device may make or widen one (12.d, 12.f).

## Migration

None is required for a deployment that declares no relay. A configuration that points a surface's `url` at a paid host receives a warning for one minor release and then an error, each naming the `[[relay]]` form (decision 2).

## Consequences

- The relay becomes a first-class, reviewable thing and the sovereign host's authority is a property of the type, not of care.
- Most paid platforms stay declared-only for a long time: no adapter exists for any of them except the forge and Azure, and the ADR says which are likely infeasible rather than promising them.
- Narrow ports (tracker, docs, cloud, forge) must grow verbs before any sync is possible; that is the real cost and it falls in the child lanes.

## Alternatives rejected

- **The paid platform as primary, the sovereign host as a backup:** it is the exact inversion 8.b forbids, and it makes the owner's data hostage to a vendor.
- **A relay that bypasses the lane:** it would open a second path to a surface and defeat 8.f's ordering, idempotency and visible backlog.
- **Reinterpreting `[<surface>] url` as a relay when it names a paid host:** a silent change of meaning for an existing config; refusing and naming the migration is safer.
- **One generic bidirectional sync with a last-writer-wins rule:** it lets the paid side overwrite the source of truth.

## Verification owed at implementation

That the forge protocol can gain a change-request verb without breaking the three existing forge adapters; that a mirrored head's identity is checked against the sovereign head before any verdict is reused; that no platform in decision 4 marked "unverified" is built on before its interface is confirmed; that a relay's `deferred` backlog is visible as queue depth; and that the config refusal fires for every declared-only platform name and for none of the sovereign ones.

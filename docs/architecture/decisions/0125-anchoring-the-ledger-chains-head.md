# 0125 — Anchoring the ledger chain's head

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** ADR-0003, ADR-0004, ADR-0055; sub-doctrines 7.a (`docs/governance/doctrines.md:74`), 7.c (`:84`), 8.a (`:142`), 8.b (`:165`), 10.a (`:560`), 10.f (`:594`) ·
**Issue:** [#831](https://github.com/the-vibey-project/vibey/issues/831), from #301

## Context

Paths are under `src/vibey/` unless they start with `docs/`.

- Each event's link is a SHA-256 over the previous link and every stored field, starting from a per-project genesis, derived from the rows and stored nowhere (`domain/engine/services/ledger_chain.py:2-18`, `:78`, `:82`).
- A chunk `a..b` verifies from `link(a-1)` and `link(b)` (`ledger_chain.py:19-26`).
- `verify` takes `prev_link` and `anchors`, and reports an anchor the walk never reached as a finding (`ledger_chain.py:118-130`, `:171-190`).
- Payload digests and range digests are computed by `Ledger.digest_event` and `digest_range` (`domain/engine/services/ledger.py:100`, `:104`).
- Triggers refuse `UPDATE`, `DELETE` and `TRUNCATE`, and the owner can still disable them (`infrastructure/engine/db/migrations/0016_ledger_append_only_guard.sql:15-17`, `:31-37`).
- The application role can only read and insert events (`infrastructure/engine/repositories/ledger_guard.py:35-40`; ADR-0055).
- A published shard's header carries the chain head over every event, before the publication policy (`application/engine/services/ledger_exporter.py:54-55`, `:68`; `infrastructure/engine/services/static_export.py:20-22`). It is not signed.
- The export is default-deny (`domain/engine/services/publication_policy.py`).
- Secrets default to OpenBao (`docs/governance/doctrines.md:191`); the adapter reads and writes secrets and has no signing call (`infrastructure/engine/services/open_bao_secrets_adapter.py:55`, `:74`).

So a database superuser can change history and recompute every link, and nothing kept elsewhere disagrees unless someone saved an earlier head.

## Threat model

| Actor | Capability | The derived chain detects | It cannot detect | What an external anchor adds |
|---|---|---|---|---|
| Outside attacker | No database write | Nothing to detect | Forged copies offered as the ledger | A signed head to compare against |
| Compromised worker | Application role: read, insert | Gaps and edits, which it cannot make | False events it appends | Nothing about truth; bounds when they appeared |
| Database superuser | Disable triggers, rewrite rows | Careless edits only | A rewrite with every link recomputed | Detects any rewrite behind the last anchor |
| Forge administrator | Rewrite or delete tags, refs, files | Not applicable | Removal of the anchor | Needs a signature and a second copy |
| Operator | All of the above, and the signing key | Careless edits only | A rewrite, re-signed and re-published | Only copies others already hold |

No anchor protects events appended after it, and none shows that an event was true when written.

## Options considered

| Option | What verifies it | Who can forge it | Cost | 8.a / 8.b / 10.a |
|---|---|---|---|---|
| a. Signed git tag or commit on the sovereign forge | Signature, then `verify(anchors=…)` | Key holder; forge admin can delete but not sign | Low: git and a key | Sovereign default; every clone keeps a copy |
| b. Self-hosted transparency log | Inclusion and consistency proofs | Its operator, unless outsiders keep checkpoints | A new service | Sovereign, not on by default today |
| c. Hosted transparency log | The same proofs | The host can refuse or drop | An account and a network dependency | A counterparty; declared-only |
| d. The public shard carrying head and signature (7.a) | Signature over the header | Key holder | Very low: the head is already there | Sovereign; only as durable as where it is published |
| e. Release artifacts | Signature on the artifact | Key holder; release editor can delete | Low, but only per release | As the forge |

## Decision

**d and a together**, per project.

- An anchor is a small signed record: chain scheme, project id, `seq`, `link(seq)`, the previous anchor's `seq` and link, and the time. It is written into new fields of the shard header and as a signed tag on the sovereign forge. Each anchor names the one before, so removing one in the middle shows.
- **Keys** live in the secrets surface, never in a workflow file. The verifier holds the public key, from the repository. Signing through OpenBao is new work.
- **Cadence:** at each phase transition and at project completion, and before each publication. A per-append anchor costs a forge write per event. The cadence and the targets are `[ledger.anchor]` keys (12.c); off by default until a key is declared.
- **Verification:** fetch the anchors, check signatures and the anchor chain, then `LedgerChain.verify(project_id, events, anchors={seq: link})`. Events after the newest anchor are reported as unanchored.
- **Missing evidence** reports as `unknown`, never `intact` (10.f): no anchor, an unreachable forge, a bad signature and a mismatch are four distinct results.
- A hosted log (c) may only be an extra, declared copy, never the sole anchor.

## Consequences

**Good.** A rewrite behind an anchor is detected by anyone holding the public key and an earlier copy, without trusting the database.

**Bad.** Key management becomes a duty; a lost or stolen key weakens every later anchor. The operator can still rewrite and re-sign where no one else kept a copy. Anchors publish how many events a project has and when.

## Interaction with storage tiers

A chunk manifest records `link(a-1)` and `link(b)` (ADR-0122). Sealing a chunk does not change any link, so anchors stay valid across tiers. To check a chunk against an anchor at `seq ≥ b`, walk the manifests: each chunk's end link must be the next one's previous link, and the walk must reach the anchored link. Anchors are not moved into the tiers; they live outside the database.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Files |
|---|---|---|---|
| anchor-record | Anchor model and canonical bytes | Pure | `domain/`, test |
| anchor-check | Verdicts over events and anchors | Four missing-evidence results | service, test |
| signer-port | Signing port and fake | No key material | interface, fake, test |
| anchor-tag | Publish a signed tag | Forge adapter | adapter, test |
| shard-signature | Sign the shard header | Exporter | service, codec, test |
| anchor-config | `[ledger.anchor]` keys and cadence | Off by default | config, test |
| ledger-verify-cli | Verify against anchors | Report unknown as unknown | command, test |

## Open decisions for the operator

- May a hosted transparency log be declared at all?
- Who holds the signing key: the operator, the deployment's secrets surface, or both?

## Verification owed

- The signing formats git supports on the target forge and how Forgejo shows and protects signed tags.
- What OpenBao offers for signing without exposing the key.
- The behaviour and proofs of Sigstore Rekor, Trillian and OpenTimestamps.
- How often a phase transition occurs in real ledgers.

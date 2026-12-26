# 0126 — Proposals that park before any project exists

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** ADR-0009; sub-doctrines 7.c (`docs/governance/doctrines.md:84`), 9.b (`:506`), 12.c (`:656`), 12.d; the no-blocked-worker, idempotent-replay and append-only non-negotiables ·
**Issue:** [#835](https://github.com/the-vibey-project/vibey/issues/835), from #87

## Context

#87 wants discovered work to reach the conductor as proposals that park as human gates, with no project created before a recorded acceptance. Paths are under `src/vibey/` unless they start with `docs/`.

- `human_gate.project_id` is `NOT NULL` and references `project` (`infrastructure/engine/db/migrations/0008_human_gate_artifact_budget.sql:3`); `job_id` is nullable (`:4`).
- `HumanGateRequest` carries no project (`application/engine/contracts/human_gate_request.py:8-13`); `HumanGateRecord.project_id` is a required `UUID` (`human_gate_record.py:12`).
- `raise_gate` inserts the project id (`infrastructure/engine/repositories/postgres_human_gate_repository.py:63-70`).
- An answer is applied once, fenced by a request id, with its account; it readies or cancels the gate's job in the same transaction (`postgres_human_gate_repository.py:129-160`).
- `vibey answer` records an actor name, `--by` being a label beside the account (`cli/engine/controllers/main.py:726`, `:768-774`; `application/engine/services/gate_answer_service.py:69-74`).
- Ledger events require a project (`infrastructure/engine/db/migrations/0002_event.sql:5`, `:18`).
- The hub decides from the gate kind whether answering spends (`domain/engine/services/hub_scope_policy.py:23-32`, `hub_scope_support.py:158`), and the agent token never holds `spend` (`hub_scope_support.py:65-68`).
- A repository path has at most one live project (`infrastructure/engine/db/migrations/0021_project_repo_live_uniq.sql:18`).
- No discovery source, proposal candidate or intake provenance exists in the tree. The `Candidate` in `domain/engine/models/candidate.py:10` is an engine-rotation type.

## Options considered

| Option | Acceptance criterion | ADR-0009 | Ledger | Replay | ORM and cost |
|---|---|---|---|---|---|
| A. A `proposal` inbox with `vibey proposals` | Held | A second human-input mechanism beside gates | Own journal | Own fence needed | New table, commands, hub surface |
| B. `human_gate.project_id` nullable for one kind | Held | Same gate, same answer path | Own journal until accepted | The existing fence | One column change; readers must allow no project |
| C. A holding project whose gates are proposals | Held only by convention: a project exists | Unchanged | On the holding ledger | Existing | Every listing, budget and worker must skip it |
| D. Ledger events only | Held | No gate | Needs a deployment stream; `event.project_id` is required | Own fence | Changes the ledger schema |

## Decision

**B**, with a small proposal table.

- **Shape.** A migration (next free number, `0025` or later) drops `NOT NULL` on `human_gate.project_id` and adds `CHECK (project_id IS NOT NULL OR (kind = 'discovery_proposal' AND job_id IS NULL))`. A table `proposal (proposal_id uuid primary key, gate_id uuid unique references human_gate, candidate jsonb, raised_at, project_id uuid null)` holds the candidate's provenance. A table `proposal_event (seq, proposal_id, kind, actor, account, at, payload)` is append-only by the same triggers as the ledger, with the kinds `raised`, `accepted`, `declined`. Both are written through the ORM seams.
- **Gate kind:** `discovery_proposal`, options `accept` and `decline`, no default answer and no timeout. It is never eligible for resolve-on-timeout (12.d: silence is not consent).
- **Who may accept.** The `vibey answer` identity, recorded with its account. Accepting starts work that spends, so the kind joins `SPEND_GATE_KINDS`: from the hub it needs `spend`, which the agent token never holds. A model cannot accept its own proposal.
- **Raising** is idempotent on a key derived from the candidate's source and identity.
- **Acceptance.** One application service, in one transaction: apply the answer (`answer_once`), append `accepted`, and create the project through the same path `vibey new` uses, with `project_id = uuid5(namespace, proposal_id)` and `ON CONFLICT DO NOTHING`. Set `proposal.project_id`. Then append a `proposal_accepted` event, with the candidate, actor and account, to the new project's ledger. The intake is built from the candidate's own arguments so its provenance is recorded at intake.
- **Replay.** The same request id returns the stored answer; the deterministic id means at most one project.
- **Declining** records `declined` with actor, account and reason in `proposal_event`. No project and no ledger event exist.

## How each non-negotiable still holds

**Never block a worker on a human.** No job exists, so nothing waits. The gate is a row.

**Idempotent under replay.** The answer fence and the deterministic project id cover a repeat at any step; the steps share one transaction.

**The ledger is append-only.** Nothing is updated in `event`. `proposal_event` is append-only by trigger. `proposal.project_id` is set once and is a pointer, not the record.

**7.c.** Raise, decision, actor and account are recorded for accepted and declined proposals.

## Consequences

**Good.** One way to ask a person; existing notification and answer paths apply.

**Bad.** Every reader that assumes a gate has a project must change: record types, `vibey gates`, the hub, telemetry's gate counter and notices. A declined proposal lives outside any project ledger, so ledger search does not find it until a deployment-level record exists.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Files |
|---|---|---|---|
| proposal-migration | Nullable gate project, proposal tables | Migration and ORM | migration, models, test |
| gate-without-project | Readers allow no project | Types and listings | contracts, repository, test |
| proposal-scope | The kind spends | Hub policy | `hub_scope_support.py`, test |
| proposal-raise | Idempotent raise | Service and fake | service, interface, test |
| proposal-accept | One-transaction acceptance | Service | service, test |
| proposal-cli | List and show proposals | Command | controller, test |
| proposal-ledger-kind | `proposal_accepted` and its publication rule | Ledger and policy | domain, test |

## Open decisions for the operator

Out of this record's scope and not answered. From #87, word for word:

1. > **Fiat-paying bounties:** 10.b forbids fiat processors. Should they be excluded entirely,
   > or listed for FOSS-only (unpaid) contribution?
2. > **Sources:** which forges and bounty platforms first? Is a public hosted forge's search
   > API acceptable as a *read* source under 8.a/8.b, as long as vibey's own forge stays
   > sovereign?
3. > **Rate caps:** the daily PR cap and the staleness window (runbook 21 asks for them).

## Verification owed

- That the project creation `vibey new` performs can share the answer's transaction.
- Every reader of `human_gate.project_id`, found by the type checker once the field is optional.
- The candidate type and its intake arguments, which are not built.

# 0113 — vibey's own operations consume each sovereign surface through its port, behind one shared consumer shape

**Status:** proposed · **Date:** 2026-12-19 · **Cites:** sub-doctrines 7.c (`src/vibey_tools/gh/docs/doctrines.md:84`), 8.b (`:165`), 8.f (`:380`), 8.g (`:402`), 9.b (`:506`), 10.e (`:584`), 10.f (`:586`), 12.c (`:648`), SD-01 §1 · **Related:** ADR-0042, ADR-0043, ADR-0044, ADR-0047 and its draft surface-lane record (`docs/plans/qwenstorm-3.0.0/specs/ADR-surface-lanes.md`), the notification lanes (`gap-surface-notify-config`, `gap-surface-notify-messaging`, `gap-surface-notify-wiring`) · **Evidence:** `origin/develop` at `e3d19a325`, read in a worktree; every `file:line` below was read at that commit · **Issue:** [#717](https://github.com/the-vibey-project/vibey/issues/717), spike for gap K2

**Owes:** six operator decisions, one line each, listed under *Open decisions for the operator*. The record decides where each consumer is triggered, what it stores and how it fails. It does not settle those six, and nothing here ratifies doctrine.

## Context

Sub-doctrine 8.b says every operational surface defaults to its sovereign option (`doctrines.md:165`). ADR-0042 gave each surface a port, an in-memory adapter and a sovereign adapter, and ADR-0043 installs the servers. Sub-doctrine 8.f is now ratified: each surface is reached through one lane per deployment, and "nothing opens a second path to a surface beside its lane" (`doctrines.md:380`). Gap K2 asks the remaining question, which is who calls the ports. At this commit the answer is still almost nobody: `build_app` (`src/vibey/bootstrap.py:1379`) selects the adapters and hands them on (the SIEM port at `bootstrap.py:1767`), and nothing in `src/vibey` reads a surface port to do vibey's own work.

Three facts in the issue were true when it was written and are not now. I corrected each before relying on it.

- **Engine credentials are no longer inherited from the process environment.** The issue cites `loop_process_adapter.py:162`, `:184` and `:385`; those lines no longer say that. An engine session's environment is built from an allow-list, never copied (`src/vibey/infrastructure/engines/engine_environment.py:1-20`): system basics, the engine's own declared variables and its `auth_env` (`src/vibey/domain/engine.py:277`), and whatever the project's stored config declares. `MODEL_SESSION_FORBIDDEN` keeps vibey's own variables and anything shaped like a database credential off the list. `EngineEnvironmentPolicy.with_overlay` (`engine_environment.py:111`) already lets a caller add values for one session. That is the seam the secrets consumer uses.
- **`PromptShield` is called in production.** The issue says none of the three guards is. `hub_digest.py` builds one (`src/vibey/domain/hub_digest.py:52`) and sanitises text with it (`:308`). That is a pure domain call that reports nothing. The other two guards are still uncalled: `CommandClassifier` (`src/vibey/domain/command_guard.py:179`; the older `scan_command` is at `:114` and `CommandSecurityPolicy` at `:125`, both referenced only by `tests/domain/test_adversarial_command_guard.py`) and `MutationScope` (`src/vibey/domain/scope_guard.py:22`). The design handler uses a different guard, `DESIGN_DEFAULT_SCOPE` (`src/vibey/application/design_handler.py:47`).
- **A notification sink already exists.** `NotificationSink` (`src/vibey/application/interfaces/observability.py:34`) is called when a phase move commits (`PostgresProjectRepository.announce`, `src/vibey/infrastructure/db/project_repository.py:343-372`) and for gate notices (`src/vibey/application/worker.py:378`). The three notification lanes teach it to deliver through the messaging, email and SMS ports.

Where this record says "the catalogue" it means the surface operation catalogue of #906, `src/vibey/domain/surface_catalogue.py`. It is in [PR #2077](https://github.com/the-vibey-project/vibey/pull/2077) and is **not on `develop` yet**, so none of its rows is a line I could cite here.

Other anchors in the issue were stale line numbers for things that still exist (`config.py:308-315` is now `SiemConfig`, `src/vibey/domain/config.py:478`). Where I could not find a thing, I say so instead of citing a line.

## Decision

### The shape every consumer shares

Each of the eight new consumers is an application-layer class with an interface beside it (ADR-0016), built in `build_app` from the port in `AppResources`. It sees only the port. Under the `direct` transport the port is the sovereign or in-memory adapter; under ADR-0047's `queue` transport it is the lane client. The consumer cannot tell, so it runs unchanged under both.

1. **Trigger.** A consumer runs after the thing it mirrors has committed, never inside the transaction, so a surface being down cannot undo a phase move (the existing rule in `announce`, `project_repository.py:343-344`).
2. **Never blocks a job.** A consumer catches the surface's failure, returns a `SurfaceOutcome` (`delivered`, `accepted`, `skipped` or `failed`, plus a reason) and the job goes on. This is non-negotiable 1. The one exception is a missing credential for an engine, in consumer 1, which parks the job for a person.
3. **Idempotency.** Every create or send passes `idempotency_key = sha256("vibey/<consumer>/<project_id>/<cycle>/<natural id>")`, derived from facts already in the ledger, so a replayed job computes the same key (ADR-0047 lanes S04–S06 add the keyword). Where the backend cannot honour a key, the lane's recorded-key guard does (`docs.create_page`, `email.send_email` and `sms.send_sms` are the guarded rows of the surface operation catalogue).
4. **One mapping table.** Anything that needs a remote id back persists it in a single generic table, `surface_record (project_id, surface, kind, local_id, remote_id, idempotency_key, created_at)`, insert-once with a unique `(surface, idempotency_key)`, behind an `orm-*` seam and never raw SQL. The next free migration is 0024 if ADR-0112's table has not taken it. Both records name 0024 as next free, so whichever lands second renumbers.
5. **Ledger.** Each attempt appends one `SurfaceOperationRecorded` event: surface, operation, consumer, key and outcome. It never carries a value, a body or a recipient (7.c, SD-01 §1). A redaction is itself an event, never a silent omission.
6. **Configuration (12.c).** `[surface_consumers.<name>]`, each with `enabled` defaulting to `false` and an environment override `VIBEY_SURFACE_<NAME>_ENABLED`; the per-consumer keys are named below. A key is a decision left to the next adopter, so none is hard-coded.
7. **Unconfigured deployments.** The in-memory adapter keeps what it is given in the process and loses it at exit. A consumer that is enabled over an in-memory adapter still runs, so tests work, but `vibey doctor` says "in-memory: nothing leaves this process" for it (10.f). A consumer that is disabled makes no call.
8. **Measurements (8.g).** Once `gap-measure-port` exists, each consumer records attempts, failures and latency under `surface_consumer.<name>`. Until then it records only the ledger event.
9. **Proof it reached a real server.** `vibey doctor` reports per consumer which adapter class is wired and, when a `vibey surface ping` command exists, its answer. That command is specified (`surfaces-cli-serve-ping`) and not built; `git grep "surface ping" src docs/reference` finds nothing at this commit. Until then doctor reports the adapter class and says it did not ping.

### 1. Secrets from OpenBao (`SecretsPort`)

- **Trigger.** At engine-session launch, in the code that builds the session environment (`EngineEnvironmentPolicy`, `engine_environment.py:149`, `with_overlay` at `:111`): for each name in the engine's `auth_env` that the project maps to a secret, read it with `get_secret` and pass it as the session's overlay. Read per job, never at worker start, so a rotated key takes effect on the next job.
- **What moves.** The paid engines' keys (`EngineDescriptor.auth_env`, `domain/engine.py:277`), through a declared map `[surface_consumers.secrets.map]` of `ENV_NAME = "openbao/path"`. Forge tokens stay out: `vibey-gh` names an environment variable and never holds a value (`src/vibey_tools/gh/vibey_gh/config.py:317`, `:339-341`), is dependency-free, and runs in CI where OpenBao is not reachable. **What cannot move:** the OpenBao address and token, the database and queue credentials (they are in `MODEL_SESSION_FORBIDDEN` already), and the AMQP credentials. A secret store cannot hold the key to itself.
- **Precedence.** A value already present in the environment wins; `SecretsPort` fills only what is absent. The operator's explicit override stays an override (12.c), and a deployment with no OpenBao behaves exactly as today.
- **Failure.** An unreachable OpenBao, or a mapped key with no value, fails loudly to a person: the job parks on the existing `engine_misconfigured` gate (the same gate kind `review_publish_handler.py:53` uses for a publisher that is not ready), never a silent fall back to an empty key, and never a thread waiting on stdin (non-negotiable 1).
- **Handling.** Values are never cached, never written to the cache surface, never put in the ledger, and are registered with the redactor for that session so a model's echo of one is masked (7.c).
- **Idempotency key.** None; `get_secret` is a read. `set_secret` is not called by this consumer.
- **Persistence.** None.
- **Config keys.** `enabled=false`, `map` (empty table), `fail_mode="park"`.
- **In-memory and `queue`.** In-memory returns only what a test seeded; with nothing mapped nothing is read. Under `queue`, a `get_secret` answer crosses the broker (ADR-0047's security note). See *Open decisions*.
- **Child lanes:** `gap-surface-secrets-credentials`.

### 2. Work items mirrored to Plane (`IssueTrackerPort`)

- **Trigger.** When the decomposed plan is enqueued in one transaction (`BuildDecomposeHandler`, `src/vibey/application/build_decompose_handler.py:62`; the transaction is described at `:20`), after commit.
- **What becomes a ticket.** One ticket per `WorkItem` (`src/vibey/domain/plan.py:41`): title from `title`, description from its acceptance ids and `verification`. Human gates stay gates; a person already sees them through the notifications consumer, and a gate must not become a second place to answer (non-negotiable 1).
- **Status flow.** One way, vibey to Plane, in this version. The port has only `create_ticket` and `get_ticket_status` (`src/vibey/application/interfaces/tracker.py:10-16`). A real mirror would need `update_ticket_status` and `add_comment`; this record names them and does not add them, because adding a verb widens a ratified port (ADR-0042) and each adapter and fake with it.
- **Idempotency key.** `sha256("vibey/tracker/<project_id>/<cycle>/<item_id>")`. Plane honours a key natively (`create_ticket` is a `native` row of the catalogue).
- **Persistence.** `surface_record(kind="work_item", local_id=item_id, remote_id=<ticket id>)`.
- **Failure.** Recorded; the item still runs. A later run of the same job computes the same key and creates nothing twice.
- **Config keys.** `enabled=false`, `project_prefix=""`.
- **In-memory and `queue`.** The in-memory tracker hands back sequential ids and forgets them; under `queue` `create_ticket` is an answering call, so the consumer waits for the reply it needs for the map.
- **Child lanes:** `gap-surface-tracker-mirror`.

### 3. Accepted specs and ADRs published to BookStack (`DocsPort`)

- **Trigger.** Design acceptance: `DesignAcceptanceService.accept` (`src/vibey/application/design_acceptance.py:63`, class at `:47`), after the transition is allowed and committed.
- **Content.** The accepted design spec as one page: the project name, cycle, acceptance ids and the spec body. It is rendered from the stored spec (`FileDesignSpecRepository`, `src/vibey/infrastructure/db/design_spec_repository.py:22`), never from a model's rewrite of it.
- **Page map and re-acceptance.** `surface_record(kind="design_spec", local_id=<project_id>:<cycle>, remote_id=<page id>)`. The first acceptance is `create_page`; a re-acceptance in a later cycle for the same project finds the row and calls `update_page`.
- **Idempotency.** `create_page` is guarded (BookStack has no key, ADR-0047 §3), so the lane's recorded key is what keeps a replay from creating a second page. The consumer passes `sha256("vibey/docs/<project_id>/<cycle>/spec")` and, on a replay, finds the existing row first.
- **This repository's own ADRs.** Out of scope. They are published by the docs site and the book (`properdocs.yml`), which 8.b already treats as the first documentation surface. Mirroring them into BookStack would make a second copy that can drift (12.c).
- **Failure.** Recorded; acceptance has committed and stays committed.
- **Config keys.** `enabled=false`, `shelf=""`, `book_per_project=true`.
- **In-memory and `queue`.** As consumer 2.
- **Child lanes:** `gap-surface-docs-publish`.

### 4. Visual media, review artifacts and handoff briefs in Garage (`BlobPort`)

- **Copy, not move.** The files stay the source of truth: `FileVisualInventoryRepository` (`src/vibey/infrastructure/db/visual_inventory_repository.py:27`), `FileReviewArtifactWriter` (`src/vibey/infrastructure/review_artifact_writer.py:13`), `FileDesignSpecRepository` (`design_spec_repository.py:22`) and the handoff ledger, which `GuardedLedgerWriter` writes into the receiving worktree (`src/vibey/infrastructure/ledger/guarded_ledger_writer.py:20-23`, called from `rotation_seed.py:75` and `wind_down.py:156`). Non-negotiable "the full ledger is always written to disk inside the receiving worktree" stays true; the blob is a durable replica so that losing a machine does not lose an artifact (sub-doctrine 10.h, "work outlives the machine").
- **Trigger.** After each writer returns, a consumer uploads what it wrote.
- **Bucket and key.** Bucket `[surface_consumers.blob] bucket`, default `vibey`. Key `<project_id>/<cycle>/<kind>/<sha256>.<ext>`: content-addressed, so a replay writes the same bytes to the same key and `put_blob` (an `overwrite` row) is idempotent without a key.
- **Locator.** The `put_blob` answer is recorded in `surface_record(kind=<kind>, remote_id=<locator>)` and in the ledger event. The ledger holds a locator and a hash, never the bytes.
- **Above the lane's inline limit.** ADR-0047's draft sets `inline_max_bytes` to 8 MiB (`ADR-surface-lanes.md:382`). The consumer does not stream; above the limit it records `skipped: too large` with the hash and the local path, and the file stays where it is. See *Open decisions*.
- **Failure.** Recorded.
- **Config keys.** `enabled=false`, `bucket="vibey"`, `kinds=["review_artifact","visual","design_spec","handoff"]`.
- **In-memory and `queue`.** In-memory keeps bytes in the process; under `queue` the bytes travel as base64 in the request body, which is what the limit bounds.
- **Child lanes:** `gap-surface-blob-artifacts`.

### 5. Security findings to Wazuh (`SiemPort`)

**Finding.** Two of the three guards have no production caller: `CommandClassifier` (`command_guard.py:179`) and `MutationScope` (`scope_guard.py:22`). `PromptShield` is used by `hub_digest.py:52` and `:308` only to sanitise text for the hub digest; it reports nothing. A finding cannot be sent for a check that never runs, so the order is fixed: **`gap-guards-wired` first, `gap-surface-siem-findings` after it.**

- **Where each guard is enforced.**
  - `CommandClassifier`: in `GateRunner.run` (`src/vibey/infrastructure/build/gate_runner.py:164`), on the argv, before anything launches. A gate's argv is declared code, so a block means the declaration is wrong, and it fails the step.
  - `PromptShield`: on untrusted issue and review text before it enters a prompt. The call sites are to be found by the lane; I did not locate them and do not guess.
  - `MutationScope`: where vibey itself writes into a worktree (the guarded ledger writer and the artifact writers), not on an engine's own writes, which run inside the container's boundary (`engine_environment.py:1-20`).
- **Block or report.** Every guard ships in `mode = "report"`: it records the finding and lets the step go. It moves to `block` per guard by configuration once the measured false-positive rate (8.g) is known. `test_adversarial_command_guard.py` already pins four confirmed evasions of the classifier as strict expected failures, so enforcement before they are fixed would be a tripwire with known holes; report-first is the honest setting.
- **Document sent to `send_event`.** Index `[siem] index`, default `vibey-audit` (`src/vibey/domain/config.py:478-484`). Fields: `@timestamp`, `vibey.project_id`, `vibey.cycle`, `vibey.phase`, `vibey.guard`, `vibey.rule`, `vibey.severity`, `vibey.action` (`blocked` or `reported`) and `vibey.subject_sha256`. Never the command or the text: the subject is hashed, because the event is a personal-data row under SD-01 §1 (`siem.send_event.event` is a `personal` parameter in the catalogue).
- **Idempotency.** `send_event` is `native`; the key is `sha256("vibey/siem/<project_id>/<cycle>/<guard>/<subject_sha256>")`.
- **Failure.** "A sink that is down must not fail the work that produced the event" (`src/vibey/application/interfaces/siem.py`, the port's own docstring).
- **Persistence.** None beyond the ledger event.
- **Config keys.** `enabled=false`, `mode.command="report"`, `mode.prompt="report"`, `mode.scope="report"`.
- **In-memory and `queue`.** In-memory collects events in the process; under `queue` `send_event` is an `accept` row, so the consumer records `accepted`, not `delivered`.
- **Child lanes:** `gap-guards-wired`, then `gap-surface-siem-findings`.

### 6. Project configuration through Infisical (`ConfigStorePort`)

- **What moves: nothing is authoritative there.** `vibey.toml` stays the one declared source (12.c). Infisical holds a one-way published mirror of the non-secret runtime keys that `vibey new` already copies into a project's stored config (`load_runtime_config_from_path`, `src/vibey/infrastructure/config_loader.py:286-312`). It is never read back to change behaviour, so there are not two sources of truth.
- **Key scheme.** `vibey/<project name>/<table>.<key>` with a JSON value.
- **Secrets stay out.** A key whose name matches the secret-name pattern, or that the catalogue marks `sensitive`, is refused with a reason; secrets belong to consumer 1. (The catalogue marks `create_config.value` itself `sensitive` because a lane cannot see what a caller put in it.)
- **Read-back use.** `get_config` is called only by `vibey doctor` for a drift check: the repository's value against Infisical's, reported, never applied.
- **Trigger.** `vibey new` and an explicit `vibey config publish`. Never from a job.
- **Idempotency.** `create_config` is an `overwrite` row; the same key written again leaves the same state.
- **Persistence.** None.
- **Failure.** Reported by the command that called it; nothing is running that could be blocked.
- **Config keys.** `enabled=false`, `prefix="vibey"`.
- **In-memory and `queue`.** In-memory keeps pairs in the process; under `queue` both operations answer or ack.
- **Child lanes:** `gap-surface-config-store`.

### 7. A first real cache consumer (`CachePort`)

- **Choice.** The answers of `IssueTrackerPort.get_ticket_status` (consumer 2), the first item on ADR-0047 §10's list of values that cost more than the lane's p99 or are shared between processes. I did not find a model-catalogue probe in `src/vibey/infrastructure/engines` to cache instead, so I do not name one. The process-local help-text memo (`loop_process_adapter.py:68`) stays local, as ADR-0047 keeps it.
- **Key and TTL.** `vibey:tracker:status:<ticket_id>`, TTL `[surface_consumers.cache] status_ttl_seconds`, default 60.
- **Coherence.** The precondition is that vibey is the only writer of its own cache keys, which holds. The cached *value* can be up to one TTL behind Plane, because people change Plane directly. So it is used for display (`vibey status`, doctor), never for a decision.
- **Idempotency.** `set` is an `overwrite` row; none needed.
- **Failure.** A cache miss or error means "ask Plane". A cache is never the source of truth.
- **Persistence.** None.
- **Config keys.** `enabled=false`, `status_ttl_seconds=60`.
- **In-memory and `queue`.** In-memory is a dict with expiry; under `queue` `get` answers and `set`/`delete` ack.
- **Child lanes:** `gap-surface-cache-consumer` (depends on consumer 2).

### 8. Delivered files in Nextcloud (`FilesPort`)

- **What is delivered.** The project's exported bundle at DONE: the final spec, the review artifacts and any paths the project declares in `[surface_consumers.files] paths` (default empty, so nothing leaves unless declared). I did not find a "release artefact" concept in the code to deliver, so I do not invent one.
- **Trigger.** The move to DONE, hooked where notifications already are (`announce`, `project_repository.py:343-350`, `done = settled.phase is Phase.DONE`), so it fires for a local completion and a deployed one alike. `review.publish` (`review_publish_handler.py:53`) is not the trigger because `publish.mode = off` never reaches it.
- **Path scheme.** `vibey/<project name>/<project_id>/cycle-<n>/bundle.tar.gz`.
- **Locator.** The URL `upload_file` returns is recorded in `surface_record(kind="bundle")` and the ledger event, and `vibey status` shows it.
- **Idempotency.** `upload_file` is an `overwrite` row: the same path with the same bytes is the same state.
- **Failure.** Recorded. The project is DONE regardless.
- **Config keys.** `enabled=false`, `root="vibey"`, `paths=[]`.
- **In-memory and `queue`.** In-memory keeps bytes in the process; under `queue` the 8 MiB inline limit applies as in consumer 4.
- **Child lanes:** `gap-surface-files-delivery`.

### 9. Notifications, completed

The three specified lanes are decided as written: `gap-surface-notify-config` (the keys), `gap-surface-notify-messaging` (delivery through `MessagingPort`, `EmailPort`, `SmsPort`) and `gap-surface-notify-wiring` (`build_app` builds the service after the ports it needs). The existing sink and its two call sites are the trigger (`announce`, `project_repository.py:343-372`; `worker.py:378`). Follow-ups:

- **Idempotency.** Pass `idempotency_key = sha256("vibey/notify/<project_id>/<cycle>/<kind>/<channel>")` once S04–S06 add the keyword. Email and SMS have no backend key (guarded rows), so the lane's guard is what prevents a second message.
- **Failure classifiers.** `announce` decides a delivery failed by calling `_notification_failed(result)` (defined at `project_repository.py:176`, called at `:371-372`); the worker has its own check. Both must learn the new result keys together, or one will treat a parked send as delivered.
- **Ledger and measurement.** Each delivery is recorded as a `SurfaceOperationRecorded` event (7.c) and measured (8.g, `gap-measure-port`).
- **Child lanes:** `gap-surface-notify-idempotency`, `gap-surface-notify-failure-classifier`, `gap-surface-notify-ledger`.

### Which consumer lands first after notifications

**Docs publish (consumer 3).** It is operator-visible, low volume, has a single trigger, handles no secrets, and exercises the two hardest shared pieces: the `surface_record` table and a guarded create. A defect there shows up on one page, not in every engine launch. Secrets lands later, because it touches every session and needs the broker decision first.

## Child lanes

| Lane | Scope | Files | Depends on |
|---|---|---|---|
| `gap-surface-records` | the `surface_record` table, its `orm-*` seam and the `SurfaceOperationRecorded` event kind | one repository, its interface, one migration, one test | the relevant `orm-*` lane |
| `gap-surface-secrets-credentials` | consumer 1: overlay from OpenBao per job, park on failure | `secrets_overlay.py` + interface + test | `gap-surface-records` not needed; the secrets decision in *Open decisions* |
| `gap-surface-tracker-mirror` | consumer 2 | `tracker_mirror.py` + interface + test | `gap-surface-records`, ADR-0047 S04 |
| `gap-surface-docs-publish` | consumer 3 | `docs_publisher.py` + interface + test | `gap-surface-records`, ADR-0047 S05 |
| `gap-surface-blob-artifacts` | consumer 4 | `blob_replicator.py` + interface + test | `gap-surface-records` |
| `gap-guards-wired` | the three guards enforced in report mode | `gate_runner.py` call, the prompt call sites, one scope call, tests | none |
| `gap-surface-siem-findings` | consumer 5: the audit document and index | `guard_findings.py` + interface + test | `gap-guards-wired`, ADR-0047 S06, `gap-measure-port` |
| `gap-surface-config-store` | consumer 6: publish and drift check | `config_mirror.py` + interface + test | none |
| `gap-surface-cache-consumer` | consumer 7 | `status_cache.py` + interface + test | `gap-surface-tracker-mirror` |
| `gap-surface-files-delivery` | consumer 8 | `bundle_delivery.py` + interface + test | `gap-surface-records` |
| `gap-surface-notify-idempotency` | the derived key on each notify send | one file + test | the three notify lanes, S04–S06 |
| `gap-surface-notify-failure-classifier` | both classifiers learn the new result keys | the two classifier sites + tests | the three notify lanes |
| `gap-surface-notify-ledger` | notifications recorded and measured | one file + test | `gap-surface-records`, `gap-measure-port` |

Each is sized for one source file plus its interface and one test file. A lane that persists depends on the `orm-*` seam for its table; a lane that measures depends on `gap-measure-port`. I added `gap-surface-records` because five consumers share the table, and a table written five times is five migrations.

## How each non-negotiable still holds

- **Never block a worker on a human.** A consumer never waits for a person. The one park, a missing engine credential, is a parked job plus a gate row, the shape the rule requires.
- **Credits are not a rate limit.** Nothing here touches `CreditsExhausted`; a surface outage is a failed outcome, never a capacity signal.
- **A capacity rejection outranks a completion claim.** A consumer reports only what it did; it never marks a job complete.
- **`domain/` stays pure.** The consumers are application classes, the adapters are infrastructure; nothing here adds I/O to `domain/`.
- **Dogfood the family.** Retry and dead-letter come from ADR-0047's lane and `vibey_bootstrap`, not new code (10.e).
- **Everything as code.** Every behaviour has a key with a default and an environment override (12.c).
- **Classes with interfaces.** Each consumer is a class with an interface beside it (ADR-0016, 9.b).
- **Every job is idempotent under replay.** Each create carries a key derived from ledger facts; each overwrite is naturally idempotent; the lane guards the rest.
- **The ledger is append-only.** Consumers append events and never edit one.

## Security impact

- **Secret values cross the broker under `queue`.** `get_secret` answers travel on a reply queue. That needs TLS off loopback, an exclusive per-request reply queue and a redaction that applies to the reply as well as the request. Whether to accept it is the operator's, below.
- **Personal data.** Email, SMS and message bodies and recipients are `personal` parameters; the ledger event holds none of them. SIEM subjects are hashed.
- **The guards ship in report mode,** so they add visibility and no new way to stop a run. Moving one to `block` is a recorded configuration change.
- **The mapping table holds remote ids and keys, not content.**

## Migration

Everything is off by default, so an existing deployment changes nothing on upgrade. Order: `gap-surface-records`, the notification lanes, docs publish, then the rest in the order the lane table implies. A deployment enables one consumer at a time and watches `vibey doctor` before the next. The migration number for `surface_record` is the next free one at implementation time.

## Consequences

- vibey finally uses the surfaces it installs, one at a time and visibly.
- A new table, one new event kind and about twelve new classes.
- A consumer that is enabled over an in-memory adapter is allowed and labelled, which costs a doctor line and keeps tests honest.
- Plane's mirror is one-way until two port verbs are added.
- Consumers 6 and 7 are the least valuable and are last in order; they are here because 8.f names the surfaces, not because they are urgent.

## Alternatives rejected

- **One service that mirrors everything.** It would be a large class with nine triggers. Rejected for ADR-0016 and because a defect in one mirror would stop the rest.
- **Move, not copy, the artifacts to Garage.** It would break the rule that the handoff ledger is on disk in the worktree, and it makes the blob the only copy.
- **Two-way config sync with Infisical.** Two sources of truth, which 12.c forbids.
- **Enforcing the guards at once.** The classifier's confirmed evasions are pinned as expected failures; enforcement would give a false sense of cover.
- **Per-consumer mapping tables.** Five migrations for one shape.
- **Reading forge tokens through OpenBao inside `vibey-gh`.** It is dependency-free and runs where OpenBao is not.

## Open decisions for the operator

1. **Secrets across the broker.** Accept `get_secret` answers crossing RabbitMQ under `queue` (with TLS, an exclusive reply queue and reply redaction), or keep secrets on a direct path and amend 8.f's "nothing opens a second path"? I recommend neither be decided until a lane exists.
2. **Missing credential.** Park the job (this record) or fail it?
3. **Large artifacts.** Add a by-reference upload path for files over the inline limit, or leave them local?
4. **Plane's verbs.** Add `update_ticket_status` and `add_comment` to `IssueTrackerPort` (a ratified-port change), or keep the mirror one-way?
5. **Guards.** Agree to report-first, and name the false-positive rate at which each moves to `block`.
6. **Which consumer first.** Docs publish is my recommendation; say if you would rather start with secrets.

## Verification owed at implementation

- Each `file:line` above resolves at the commit named in the header; re-run the check when a lane lands, because several anchors in the issue had moved.
- A replayed job creates no second ticket, page or message, with a fake backend that has no key (docs, email, SMS) and one that has (tracker, messaging).
- A failing surface leaves the job and the phase move committed.
- A missing mapped secret parks the job on `engine_misconfigured` and writes no value anywhere.
- The ledger event holds no value, body, recipient or path of a secret.
- `vibey doctor` shows `in-memory` for a consumer over the in-memory adapter and the real adapter class otherwise; the ping evidence is owed until `vibey surface ping` exists.
- The 8 MiB boundary: one file just under and one just over.
- The SIEM document has no command or text, only hashes, and the classifier's four pinned evasions are still pinned as expected failures when it runs in report mode.
- Everything above on both Arch Linux and macOS (8.h). I ran no surface call and no test for this record.

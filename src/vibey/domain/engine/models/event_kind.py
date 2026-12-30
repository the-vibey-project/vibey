# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class EventKind(StrEnum):
    SESSION_SEEDED = "SessionSeeded"
    TURN_REQUESTED = "TurnRequested"
    TURN_COMPLETED = "TurnCompleted"
    TOOL_INVOKED = "ToolInvoked"
    # Turn text kept for replay -- a prompt echo, an assistant message, or a
    # streamed fragment. Never a turn boundary: TURN_REQUESTED and
    # TURN_COMPLETED are exactly one each per real turn, and the budget brake
    # counts TURN_COMPLETED, so text that rides alongside a turn lands here.
    TRANSCRIPT_RECORDED = "TranscriptRecorded"
    FILE_EDITED = "FileEdited"
    VERDICT_RENDERED = "VerdictRendered"
    CAPACITY_REJECTED = "CapacityRejected"
    QUESTION_ASKED = "QuestionAsked"
    # A DESIGN stage that was considered and needs no question: the intake or an earlier answer
    # already settles it. Without a record, a stage with nothing asked reads as "not asked yet"
    # and is asked again for ever.
    STAGE_SETTLED = "StageSettled"
    ANSWER_GIVEN = "AnswerGiven"
    DECISION_RECORDED = "DecisionRecorded"
    ASSUMPTION_STATED = "AssumptionStated"
    FINDING_RAISED = "FindingRaised"
    FINDING_RESOLVED = "FindingResolved"
    ARTIFACT_PRODUCED = "ArtifactProduced"
    SAVEPOINT_CREATED = "SavePointCreated"
    HANDOFF_INITIATED = "HandoffInitiated"
    HANDOFF_ACCEPTED = "HandoffAccepted"
    PHASE_TRANSITIONED = "PhaseTransitioned"
    BUDGET_SPENT = "BudgetSpent"
    VISUAL_DESIGN_OPTED_IN = "VisualDesignOptedIn"
    VISUAL_DESIGN_DECLINED = "VisualDesignDeclined"
    VISUAL_DESIGN_ACCEPTED = "VisualDesignAccepted"
    VISUAL_DESIGN_WAIVED = "VisualDesignWaived"
    # A person decided one revision of a generated asset (accept, waive or regenerate), and the
    # visual direction was rejected (the stage routes back to DESIGN). Trusted: only a gate
    # answer writes them, and they are the evidence the visual-ready guard reads.
    VISUAL_ASSET_DECIDED = "VisualAssetDecided"
    VISUAL_DIRECTION_REJECTED = "VisualDirectionRejected"
    DEPLOYMENT_OPTED_IN = "DeploymentOptedIn"
    DEPLOYMENT_DECLINED = "DeploymentDeclined"
    # The last step of a delivered project: its work was pushed (a pull request opened, or a new
    # repository created), or the operator chose not to. Never a deployment.
    PUBLISH_COMPLETED = "PublishCompleted"
    PUBLISH_SKIPPED = "PublishSkipped"
    # A derived, append-only delivery forecast. It is not spend itself: the payload
    # carries measured usage, planned usage and the material/calculus basis.
    DELIVERY_ESTIMATE_RECORDED = "DeliveryEstimateRecorded"
    # Where the work a project delivers was found; recorded once, at creation.
    PROJECT_SOURCE_RECORDED = "ProjectSourceRecorded"
    # One surface operation's outcome and its measurement (7.c, 8.g).
    SURFACE_OPERATION_RECORDED = "SurfaceOperationRecorded"
    # A surface request set aside for a person.
    SURFACE_OPERATION_PARKED = "SurfaceOperationParked"
    # A person granted a parked surface operation.
    SURFACE_OPERATION_REQUEUED = "SurfaceOperationRequeued"
    # An iteration's CDD distance and trajectory (ADR-0039).
    TRAJECTORY_RECORDED = "TrajectoryRecorded"
    # The job lifecycle (7.c): one event per queue transition, written in the same
    # transaction as the job row it describes. `JobAttemptFailed` is the queue's record of
    # an attempt; `JobFailed` below is the classified failure the defect detector reads.
    JOB_ENQUEUED = "JobEnqueued"
    JOB_CLAIMED = "JobClaimed"
    JOB_LEASE_RENEWED = "JobLeaseRenewed"
    JOB_SUCCEEDED = "JobSucceeded"
    JOB_ATTEMPT_FAILED = "JobAttemptFailed"
    JOB_DEFERRED = "JobDeferred"
    JOB_PARKED = "JobParked"
    JOB_ATTEMPTS_GRANTED = "JobAttemptsGranted"
    JOB_LEASE_EXPIRED = "JobLeaseExpired"
    JOB_RELEASED = "JobReleased"
    JOB_DISPATCHED = "JobDispatched"
    # Queue priority (ADR-0054): who moved which jobs ahead, or back, and who was
    # refused. Written in the same transaction as the job rows they describe, so the
    # rows' order fields are queue state and these events are their history.
    JOB_PRIORITY_BUMPED = "JobPriorityBumped"
    JOB_PRIORITY_UNBUMPED = "JobPriorityUnbumped"
    JOB_PRIORITY_REFUSED = "JobPriorityRefused"
    # Queue reaping (ADR-0056): one event per reap -- the object, the condition, the
    # measured value, the threshold and the action. A lease reap and a dead-letter park
    # are written in the same transaction as the rows they change; a surfaced condition
    # changes nothing and is recorded once per sighting.
    QUEUE_REAPED = "QueueReaped"
    # A project's cycle cap changed (`vibey budget set` / `clear`): the field, its old and
    # new value, who named themselves and which account ran the command. Written in the
    # same transaction as the project config it describes, so the config is the cap the
    # brake enforces and these events are its history. Not spend: nothing counts it.
    BUDGET_CAP_CHANGED = "BudgetCapChanged"
    # `vibey config refresh`: which stored settings tables and keys changed (never their
    # values), whether BUILD was planned again, who and why. Written with the change.
    PROJECT_CONFIG_REFRESHED = "ProjectConfigRefreshed"
    # ULTRA (ADR-0063). The operator started or stopped a project's ULTRA run (`vibey
    # ultra start` / `stop`, from the host): the latest of the two decides whether the
    # next BUILD pass runs, so Stop binds at the next pass boundary.
    ULTRA_STARTED = "UltraStarted"
    ULTRA_STOPPED = "UltraStopped"
    # One improvement pass of an ULTRA run finished with a done verdict: the work item,
    # the pass number and the job key of the pass enqueued after it. One per pass, so
    # a replayed pass is answered by its key and never runs twice.
    ULTRA_PASS_COMPLETED = "UltraPassCompleted"  # nosec B105 -- an event kind, not a secret
    # The no-cap declaration changed (`vibey budget no-cap` / `cap`): enabled or not,
    # who named themselves, the account and the device. The BudgetCapChanged pattern;
    # only a trusted event counts, so no engine can declare it.
    ULTRA_NO_CAP_CHANGED = "UltraNoCapChanged"
    # ETERNITY (#1178) held the host's lane back because a reading was over a limit: the
    # worker and what was read. One per back-off decision, not per poll.
    ETERNITY_BACKED_OFF = "EternityBackedOff"
    # A human gate was answered (`vibey answer`, the Kubernetes operator, any client): the
    # gate, its kind, the answer, the request that answered it, who named themselves and
    # which account ran it. Written in the same transaction as the compare-and-set that
    # records the answer on the gate, so a gate is never answered without its event and a
    # refused or replayed answer writes none. Not a design answer: `AnswerGiven` closes a
    # question the design phase asked, and is written by the phase that asked it.
    GATE_ANSWERED = "GateAnswered"
    # A human gate was closed without an answer because its project was abandoned (`vibey
    # abandon`): the gate, its kind, its job, the request that closed it, why, who named
    # themselves and which account ran it. Written in the same transaction as the move into
    # abandoned and the row it closes, so an abandoned project never leaves a gate open and
    # never closes one without saying so. Nobody answered: it is not `GateAnswered`.
    GATE_WITHDRAWN = "GateWithdrawn"
    # A device was paired with the hub, or its pairing revoked (ADR-0068): the device's id,
    # the name it gave and the scopes the host granted -- never its key. Written to every
    # project's ledger, since each project's history should say who could read it. The
    # device registry is what authentication reads; these events are the history.
    HUB_DEVICE_PAIRED = "HubDevicePaired"
    HUB_DEVICE_REVOKED = "HubDeviceRevoked"
    # Failover and handback (ADR-0070). A paid engine ran out of capacity and the work
    # moved to the sovereign engine at ULTRA; a probe of the paid engine was recorded
    # (ok or not); the work went back after a successful probe. Trusted only: no engine's
    # output maps onto these kinds, and a handback is allowed only after an ok probe.
    ENGINE_FAILED_OVER = "EngineFailedOver"
    ENGINE_PROBED = "EngineProbed"
    ENGINE_HANDED_BACK = "EngineHandedBack"
    # Hybrid engine dispatch (ADR-0079). A BUILD job was held in the queue for a local
    # slot (once per job and attempt: the wait's start, the slots it found occupied); a
    # paid engine took a job as overflow (the slots, how long the job waited, the cap and
    # what was left of it -- the cap is counted from these events); `auto` recorded a
    # measurement of local-slot contention and the mode it chose. Trusted only.
    ENGINE_SLOT_WAIT_STARTED = "EngineSlotWaitStarted"
    ENGINE_OVERFLOW_SELECTED = "EngineOverflowSelected"
    ENGINE_DISPATCH_MEASURED = "EngineDispatchMeasured"
    # Gate notices. "A person was told" is evidence, never assumed: every notice about a
    # gate -- the one when it is raised (`notice` 0) and each reminder while it waits
    # (1, 2, ...) -- is recorded as delivered on at least one channel, or as undeliverable
    # with the reason (notifications disabled, no channel, none wired, or delivery
    # failed). One event per gate and notice number: a replayed sweep records nothing.
    GATE_NOTIFIED = "GateNotified"
    GATE_NOTICE_UNDELIVERABLE = "GateNoticeUndeliverable"
    # A job's handler failed: its class, the failure's signature (the detail with ids,
    # times and counters normalized away, hashed) and the attempt. The worker reads a
    # job's last few back before offering more attempts, and raises a `defect` gate
    # instead when they were all one failure (domain/defect.py).
    JOB_FAILED = "JobFailed"
    # A DESIGN research topic that was not researched: no evidence could be obtained and
    # `[design.research] on_unavailable = "record_gap"` let the phase proceed rather than
    # wait for a person. The topic, the reason and the cycle -- never a source or findings,
    # so it can never be read as research. The synthesized spec states each one.
    RESEARCH_GAP_RECORDED = "ResearchGapRecorded"
    # The hub searched the web, or fetched one page, for a principal (ADR-0102, `/api/v1/web/*`):
    # who, the outcome, the backend that answered (`searxng`, or `brave` when the query left for
    # the backup) and, for a fetch, the hosts it reached. Never the query and never a URL: the
    # record is there so a data-leak attempt through a query or a URL is visible after the fact,
    # not to keep what was asked. Written by the hub, so trusted only.
    WEB_SEARCHED = "WebSearched"
    WEB_FETCHED = "WebFetched"
    # The snapshot a run was given (SP-LOOPS Phase 4, ruling R3): recorded by vibey before
    # the engine starts, and only for an engine that takes one. Digests and counts only --
    # the run's id, the snapshot's digest and how many plugins, skills and MCP servers it
    # held -- never a server's command, URL or environment (`domain/loop_capabilities.py`).
    # Trusted only: no runner event maps onto it. It opens, closes and spends nothing.
    LOOP_CAPABILITIES_SNAPSHOTTED = "LoopCapabilitiesSnapshotted"
    # The residency bounds a tuning pass settled on (ADR-0046 section 4, `domain/residency_tuning.py`):
    # recorded by vibey, never by a runner. Trusted only. It opens, closes and spends nothing.
    RESIDENCY_TUNED = "ResidencyTuned"
    # The route a loop's selection settled on, with its measurements (ADR-0046 section 3,
    # `domain/loop_events.py`): recorded by vibey, never by a runner. Trusted only. It opens,
    # closes and spends nothing.
    LOOP_ROUTED = "LoopRouted"
    # Whenever the choice is paidloop, vibey declares it loudly (8.a, ADR-0046 section 2): the
    # paid engine chosen and every sovereign adapter in the pool with why it could not take
    # the job. Trusted only. It opens, closes and spends nothing.
    PAID_FALLBACK_DECLARED = "PaidFallbackDeclared"
    # Engine rotation (7.c): which engine vibey chose for a BUILD job, from which candidates
    # and at what weights -- or why none could take it. Recorded by vibey, never by a
    # runner. Trusted only. It opens, closes and spends nothing, and carries no capacity.
    # An engine's health or circuit moved (vibey#641): written in the write's transaction.
    ENGINE_HEALTH_CHANGED = "EngineHealthChanged"
    ENGINE_SELECTED = "EngineSelected"
    # A measurement (8.g); the payload is `MeasurementCodec`'s.
    MEASUREMENT_RECORDED = "MeasurementRecorded"
    # The read prefetch a surface lane's capacity rule settled on, from its measured read
    # latencies (8.g, `domain/lane_capacity.py`). Trusted only. It opens, closes and spends
    # nothing.
    LANE_CAPACITY_CHANGED = "LaneCapacityChanged"
    # Evidence factors derived for rotation (8.g). Trusted only. It opens, closes and spends
    # nothing.
    WEIGHTS_DERIVED = "WeightsDerived"
    # A corpus was brought to a newer dump (#1608): the corpus, the dump's day and digest,
    # and what it replaced. In the fleet ledger. Trusted only; it opens, closes and spends
    # nothing.
    CORPUS_REFRESHED = "CorpusRefreshed"
    # A window of the ledger was copied into a sealed segment (vibey#114). It counts and
    # measures the copy; no record is changed or removed.
    LEDGER_SEGMENT_SEALED = "LedgerSegmentSealed"

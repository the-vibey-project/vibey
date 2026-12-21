# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``visual.media.generate`` / ``visual.media.poll`` handlers (plan 14.2, 14.3); the
prompt, preview, review and regenerate jobs around them are in ``media_review_handler``.

``generate`` picks a provider for one asset, pins the choice in the asset record, passes
the spend gate, reserves the estimated cost against the cycle's cap and submits;
``poll`` resumes the provider's operation, downloads, moderates and stores the result.
Neither blocks a worker: waiting is a ``Defer`` that releases the lease, and a person is
a parked gate.

Replay safety is the asset record's state machine -- ``SELECTED`` (provider pinned, so a
replay never rotates again), ``SUBMITTING`` (the provider may already hold the request,
so the same provider-side idempotency key is sent again), ``RUNNING`` (an operation id
exists), then ``READY``/``BLOCKED``. Spend is reserved *before* submission, once per
key, so a crash can only over-count, never let a paid call run uncounted.
"""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from vibey.application.engine.build_verify_handler import granted_amount
from vibey.application.engine.dto import EnqueueRequest, HumanGateRequest, JobRecord
from vibey.application.engine.interfaces.build import BudgetSource
from vibey.application.engine.interfaces.media import (
    MediaAssetStore,
    MediaPromptStore,
    MediaProvider,
    MediaProviderCatalog,
    MediaProviderError,
    MediaProviderUnavailable,
    MediaSpendRecorder,
)
from vibey.application.engine.interfaces.projects import ProjectStore
from vibey.application.engine.interfaces.system import Clock
from vibey.application.engine.interfaces.visual import VisualInventoryRepository
from vibey.application.engine.media_selection import MediaProviderSelector, NoProvider
from vibey.application.engine.ports import HumanGateRepository, JobRepository
from vibey.application.engine.worker import Defer, Failure, Outcome, Park, Success
from vibey.domain.engine.config import ConfigError, MediaConfig
from vibey.domain.engine.job import FailureClass, idempotency_key
from vibey.domain.engine.media import (
    CostEstimate,
    MediaAssetRecord,
    MediaAssetState,
    MediaGenerationRequest,
    MediaJob,
    MediaJobState,
    MediaRequirement,
    ModerationVerdict,
    media_asset_id,
)
from vibey.domain.engine.phase import Phase
from vibey.domain.engine.visual import MediaManifestEntry, VisualInventory

PROMPT_KIND = "visual.media.prompt"
GENERATE_KIND = "visual.media.generate"
POLL_KIND = "visual.media.poll"
PREVIEW_KIND = "visual.media.preview"
REVIEW_KIND = "visual.media.review"
REGENERATE_KIND = "visual.media.regenerate"
NO_PROVIDER_GATE_KIND = "media_provider_needed"
SPEND_GATE_KIND = "budget_exhausted"
"""Spend parks on the one gate kind every cap already uses, so `vibey gates answer` with
a `max_dollars` grant works for media exactly as it does for a BUILD session."""


def media_job_key(project_id: UUID, cycle: int, kind: str, *, revision: int, asset_id: str) -> str:
    """The queue's identity for one asset revision's job. The provider is chosen inside the
    job and pinned in the asset record, so the provider-scoped part of section 14.3's
    identity lives there (`MediaGenerationRequest.provider_key`)."""
    return idempotency_key(project_id, cycle, kind, f"{revision}:{asset_id}")


def media_manifest(inventory: VisualInventory) -> dict[str, MediaManifestEntry]:
    return {
        media_asset_id(surface.screen_id, entry.asset_key): entry
        for surface in inventory.surfaces
        for entry in surface.media_manifest
    }


def _settled(asset_id: str, record: MediaAssetRecord) -> Success:
    """The result of an asset that is already READY or BLOCKED: the same one the delivery
    that settled it returned, so a redelivery is indistinguishable from the first."""
    if record.state is MediaAssetState.READY:
        return Success({"asset_id": asset_id, "state": "ready", "path": record.artifact_path})
    reason = record.moderation.reason if record.moderation is not None else record.detail
    return Success({"asset_id": asset_id, "state": "blocked", "reason": reason})


class MediaPlanFanout:
    """After the plan is published, one prompt job per manifest entry; each queues its own
    generation (plan section 14.3: inventory, plan, prompt, generate, moderate, preview)."""

    def __init__(self, *, projects: ProjectStore, jobs: JobRepository, revision: int = 1) -> None:
        self._projects = projects
        self._jobs = jobs
        self._revision = revision

    async def enqueue(self, project_id: UUID, cycle: int, inventory: VisualInventory) -> int:
        project = await self._projects.get(project_id)
        if project is None or not MediaConfig.from_data(project.config).generate:
            return 0
        manifest = media_manifest(inventory)
        for asset_id in manifest:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=project_id,
                    cycle=cycle,
                    phase=Phase.VISUAL_DESIGN,
                    kind=PROMPT_KIND,
                    idempotency_key=media_job_key(
                        project_id, cycle, PROMPT_KIND, revision=self._revision, asset_id=asset_id
                    ),
                    payload={"asset_id": asset_id, "revision": self._revision},
                    work_item_id=asset_id,
                )
            )
        return len(manifest)


def _payload(job: JobRecord) -> tuple[str, int] | None:
    asset_id = job.payload.get("asset_id")
    revision = job.payload.get("revision", 1)
    if not isinstance(asset_id, str) or type(revision) is not int:
        return None
    return asset_id, revision


class _MediaHandlerBase:
    def __init__(
        self,
        *,
        projects: ProjectStore,
        assets: MediaAssetStore,
        catalog: MediaProviderCatalog,
        jobs: JobRepository,
        clock: Clock,
    ) -> None:
        self._projects = projects
        self._assets = assets
        self._catalog = catalog
        self._jobs = jobs
        self._clock = clock

    async def _config(self, project_id: UUID) -> MediaConfig | Failure:
        project = await self._projects.get(project_id)
        if project is None:
            return Failure(FailureClass.WORK, "unknown project")
        try:
            return MediaConfig.from_data(project.config)
        except ConfigError as error:
            return Failure(FailureClass.WORK, f"unusable [media] configuration: {error}")

    def _wait(self, config: MediaConfig, detail: str) -> Defer:
        return Defer(
            retry_at=self._clock.now() + timedelta(seconds=config.poll_seconds), detail=detail
        )

    async def _enqueue_preview(self, job: JobRecord, asset_id: str, revision: int) -> None:
        """Once per asset revision, however many times the poll that settled it runs."""
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=PREVIEW_KIND,
                idempotency_key=media_job_key(
                    job.project_id, job.cycle, PREVIEW_KIND, revision=revision, asset_id=asset_id
                ),
                payload={"asset_id": asset_id, "revision": revision},
                work_item_id=asset_id,
            )
        )

    async def _enqueue_poll(
        self, job: JobRecord, record: MediaAssetRecord, config: MediaConfig, *, wait: bool
    ) -> None:
        run_after = self._clock.now() + timedelta(seconds=config.poll_seconds) if wait else None
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=POLL_KIND,
                idempotency_key=media_job_key(
                    job.project_id,
                    job.cycle,
                    POLL_KIND,
                    revision=record.revision,
                    asset_id=record.asset_id,
                ),
                payload={"asset_id": record.asset_id, "revision": record.revision},
                work_item_id=record.asset_id,
                run_after=run_after,
            )
        )


class MediaGenerateHandler(_MediaHandlerBase):
    def __init__(
        self,
        *,
        projects: ProjectStore,
        inventories: VisualInventoryRepository,
        assets: MediaAssetStore,
        prompts: MediaPromptStore,
        catalog: MediaProviderCatalog,
        selector: MediaProviderSelector,
        spend: MediaSpendRecorder,
        budget: BudgetSource,
        gates: HumanGateRepository,
        jobs: JobRepository,
        clock: Clock,
    ) -> None:
        super().__init__(projects=projects, assets=assets, catalog=catalog, jobs=jobs, clock=clock)
        self._inventories = inventories
        self._prompts = prompts
        self._selector = selector
        self._spend = spend
        self._budget = budget
        self._gates = gates

    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != GENERATE_KIND:
            return Failure(FailureClass.VIBEY, f"expected {GENERATE_KIND} job")
        parsed = _payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        config = await self._config(job.project_id)
        if isinstance(config, Failure):
            return config
        if not config.generate:
            return Success({"asset_id": asset_id, "skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        entry = None if inventory is None else media_manifest(inventory).get(asset_id)
        if entry is None:
            return Failure(FailureClass.WORK, f"no media manifest entry for {asset_id!r}")
        prompt = await self._prompts.load(job.project_id, job.cycle, asset_id, revision)
        if prompt is None:
            if revision != 1:
                return Failure(
                    FailureClass.WORK, f"revision {revision} of {asset_id!r} has no recorded prompt"
                )
            prompt = entry.prompt  # a job queued before the prompt job existed
        request = MediaGenerationRequest(asset_id, entry.modality, prompt)

        record = await self._assets.load(job.project_id, job.cycle, asset_id, revision)
        providers = {p.descriptor.provider_id: p for p in self._catalog.providers_for(config)}
        if record is None:
            chosen = await self._choose(job, request, revision, config)
            if not isinstance(chosen, MediaAssetRecord):
                return chosen
            record = chosen
        if record.state in (MediaAssetState.READY, MediaAssetState.BLOCKED):
            return _settled(asset_id, record)
        provider = providers.get(record.provider_id)
        if provider is None:
            return Failure(
                FailureClass.WORK,
                f"provider {record.provider_id!r} is no longer declared for {asset_id!r}",
            )
        if record.state is MediaAssetState.SELECTED:
            parked = await self._pass_spend_gate(job, record, config)
            if parked is not None:
                return parked
            if record.estimated_cost > 0:
                await self._spend.record(
                    job.project_id,
                    job.cycle,
                    key=request.provider_key(revision=revision, provider_id=record.provider_id),
                    dollars=record.estimated_cost,
                    asset_id=asset_id,
                    provider_id=record.provider_id,
                )
            record = replace(record, state=MediaAssetState.SUBMITTING, spend_recorded=True)
            await self._assets.save(job.project_id, job.cycle, record)
        if record.state is MediaAssetState.SUBMITTING:
            submitted = await self._submit(provider, request, record, revision)
            if not isinstance(submitted, MediaAssetRecord):
                return (
                    submitted if isinstance(submitted, Failure) else self._wait(config, submitted)
                )
            record = submitted
            await self._assets.save(job.project_id, job.cycle, record)
        await self._enqueue_poll(job, record, config, wait=provider.descriptor.long_running)
        return Success(
            {"asset_id": asset_id, "provider": record.provider_id, "operation": record.operation_id}
        )

    async def _choose(
        self, job: JobRecord, request: MediaGenerationRequest, revision: int, config: MediaConfig
    ) -> MediaAssetRecord | Outcome:
        choice = await self._selector.choose(
            job.project_id,
            job.cycle,
            requirement=MediaRequirement(
                request.modality,
                allow_external=config.allow_external,
                max_cost_per_unit=config.max_cost_per_unit,
            ),
            providers=self._catalog.providers_for(config),
            config=config,
        )
        if choice.provider is None:
            if choice.missing is NoProvider.UNAVAILABLE:
                return self._wait(config, f"no {request.modality.value} provider is reachable")
            return Park(
                HumanGateRequest(
                    kind=NO_PROVIDER_GATE_KIND,
                    prompt=(
                        f"no media provider can generate {request.asset_id!r} "
                        f"({request.modality.value}). Declare one under [media.providers] in "
                        "vibey.toml (a hosted one also needs `allow_external = true` and, if it "
                        "costs anything, `declared_paid = true`), then answer to retry."
                    ),
                )
            )
        provider = choice.provider
        try:
            estimate = await provider.estimate_cost(request)
        except MediaProviderUnavailable as error:
            return self._wait(config, f"cost estimate unavailable: {error}")
        except MediaProviderError as error:
            return Failure(FailureClass.WORK, f"cost estimate refused: {error}")
        record = MediaAssetRecord(
            asset_id=request.asset_id,
            revision=revision,
            provider_id=provider.descriptor.provider_id,
            prompt_digest=request.prompt_digest,
            state=MediaAssetState.SELECTED,
            estimated_cost=estimate.amount,
        )
        await self._assets.save(job.project_id, job.cycle, record)
        return record

    async def _pass_spend_gate(
        self, job: JobRecord, record: MediaAssetRecord, config: MediaConfig
    ) -> Outcome | None:
        """`None` lets the submission proceed. A free asset never reaches the budget."""
        if CostEstimate(record.estimated_cost).is_free:
            return None
        budget = await self._budget.current(job.project_id, job.cycle)
        cap = budget.max_dollars
        gate = await self._gates.latest_for_job(job.id)
        if gate is not None and gate.answer is not None:
            granted = granted_amount(gate.answer, "max_dollars")
            cap = granted if granted is not None else cap
        if cap is None:
            return Park(
                HumanGateRequest(
                    kind=SPEND_GATE_KIND,
                    prompt=(
                        f"{record.asset_id!r} would spend ${record.estimated_cost:.2f} with "
                        f"{record.provider_id!r}, and this cycle has no dollar cap. Paid media "
                        "never runs uncapped: set one with `vibey budget set "
                        "--max-cycle-dollars N`, or answer "
                        f"--raw '{{\"max_dollars\": {budget.dollars_spent + record.estimated_cost:.0f}}}' "
                        "to grant it for this asset."
                    ),
                )
            )
        if budget.dollars_spent + record.estimated_cost > cap:
            return Park(
                HumanGateRequest(
                    kind=SPEND_GATE_KIND,
                    prompt=(
                        f"{record.asset_id!r} would spend ${record.estimated_cost:.2f} with "
                        f"{record.provider_id!r}: ${budget.dollars_spent:.2f} is spent of the "
                        f"${cap:.2f} cap. Answering --raw "
                        f"'{{\"max_dollars\": {budget.dollars_spent + record.estimated_cost:.0f}}}' "
                        "grants it for this asset only."
                    ),
                )
            )
        return None

    @staticmethod
    async def _submit(
        provider: MediaProvider,
        request: MediaGenerationRequest,
        record: MediaAssetRecord,
        revision: int,
    ) -> MediaAssetRecord | Failure | str:
        try:
            submitted = await provider.generate(
                request,
                idempotency_key=request.provider_key(
                    revision=revision, provider_id=record.provider_id
                ),
            )
        except MediaProviderUnavailable as error:
            return f"{record.provider_id} is unavailable: {error}"
        except MediaProviderError as error:
            return Failure(FailureClass.WORK, f"{record.provider_id} refused the request: {error}")
        if submitted.state is MediaJobState.FAILED:
            return Failure(
                FailureClass.WORK, f"{record.provider_id} failed the submission: {submitted.detail}"
            )
        return replace(record, state=MediaAssetState.RUNNING, operation_id=submitted.operation_id)


class MediaPollHandler(_MediaHandlerBase):
    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != POLL_KIND:
            return Failure(FailureClass.VIBEY, f"expected {POLL_KIND} job")
        parsed = _payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        config = await self._config(job.project_id)
        if isinstance(config, Failure):
            return config
        record = await self._assets.load(job.project_id, job.cycle, asset_id, revision)
        if record is None or record.state in (MediaAssetState.SELECTED, MediaAssetState.SUBMITTING):
            return Failure(FailureClass.WORK, f"{asset_id!r} has no submitted operation to poll")
        if record.state in (MediaAssetState.READY, MediaAssetState.BLOCKED):
            await self._enqueue_preview(job, asset_id, revision)
            return _settled(asset_id, record)
        provider = next(
            (
                p
                for p in self._catalog.providers_for(config)
                if p.descriptor.provider_id == record.provider_id
            ),
            None,
        )
        if provider is None:
            return Failure(
                FailureClass.WORK, f"provider {record.provider_id!r} is no longer declared"
            )
        operation = MediaJob(
            record.provider_id,
            record.operation_id,
            MediaJobState.RUNNING,
            asset_id=asset_id,
        )
        try:
            polled = await provider.poll_or_resume(operation)
            if polled.state in (MediaJobState.PENDING, MediaJobState.RUNNING):
                return self._wait(config, f"{record.provider_id} is still generating {asset_id!r}")
            if polled.state is MediaJobState.FAILED:
                await self._assets.save(
                    job.project_id,
                    job.cycle,
                    replace(record, state=MediaAssetState.FAILED, detail=polled.detail),
                )
                await self._enqueue_preview(job, asset_id, revision)  # a person decides what next
                return Failure(
                    FailureClass.WORK, f"{record.provider_id} failed {asset_id!r}: {polled.detail}"
                )
            artifact = await provider.download(polled)
            moderation = await provider.moderate(artifact)
        except MediaProviderUnavailable as error:
            return self._wait(config, f"{record.provider_id} is unavailable: {error}")
        except MediaProviderError as error:
            return Failure(FailureClass.WORK, f"{record.provider_id}: {error}")
        if artifact.size == 0:
            return Failure(FailureClass.WORK, f"{record.provider_id} returned an empty file")
        if moderation.verdict is ModerationVerdict.BLOCKED:
            await self._assets.save(
                job.project_id,
                job.cycle,
                replace(
                    record,
                    state=MediaAssetState.BLOCKED,
                    moderation=moderation,
                    artifact_digest=artifact.digest,
                ),
            )
            await self._enqueue_preview(job, asset_id, revision)
            return Success({"asset_id": asset_id, "state": "blocked", "reason": moderation.reason})
        try:
            path = await self._assets.write_artifact(job.project_id, job.cycle, revision, artifact)
        except FileExistsError as error:
            return Failure(FailureClass.VIBEY, str(error))
        await self._assets.save(
            job.project_id,
            job.cycle,
            replace(
                record,
                state=MediaAssetState.READY,
                moderation=moderation,
                artifact_digest=artifact.digest,
                artifact_path=path,
            ),
        )
        await self._enqueue_preview(job, asset_id, revision)
        return Success({"asset_id": asset_id, "state": "ready", "path": path})


__all__ = [
    "GENERATE_KIND",
    "NO_PROVIDER_GATE_KIND",
    "POLL_KIND",
    "PREVIEW_KIND",
    "PROMPT_KIND",
    "REGENERATE_KIND",
    "REVIEW_KIND",
    "SPEND_GATE_KIND",
    "MediaGenerateHandler",
    "MediaPlanFanout",
    "MediaPollHandler",
    "media_job_key",
    "media_manifest",
]

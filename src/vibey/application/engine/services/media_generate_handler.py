# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import replace

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.media_provider_error import MediaProviderError
from vibey.application.engine.models.media_provider_unavailable import MediaProviderUnavailable
from vibey.application.engine.models.no_provider import NoProvider
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services._media_handler_base import _MediaHandlerBase
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.application.engine.services.interfaces.budget_source_interface import (
    BudgetSourceInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_asset_store_interface import (
    MediaAssetStoreInterface,
)
from vibey.application.engine.services.interfaces.media_generate_handler_interface import (
    MediaGenerateHandlerInterface,
)
from vibey.application.engine.services.interfaces.media_prompt_store_interface import (
    MediaPromptStoreInterface,
)
from vibey.application.engine.services.interfaces.media_provider_catalog_interface import (
    MediaProviderCatalogInterface,
)
from vibey.application.engine.services.interfaces.media_provider_interface import (
    MediaProviderInterface,
)
from vibey.application.engine.services.interfaces.media_spend_recorder_interface import (
    MediaSpendRecorderInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_provider_selector import MediaProviderSelector
from vibey.domain.engine.models.cost_estimate import CostEstimate
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_requirement import MediaRequirement
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest


class MediaGenerateHandler(_MediaHandlerBase, MediaGenerateHandlerInterface):
    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        inventories: VisualInventoryRepositoryInterface,
        assets: MediaAssetStoreInterface,
        prompts: MediaPromptStoreInterface,
        catalog: MediaProviderCatalogInterface,
        selector: MediaProviderSelector,
        spend: MediaSpendRecorderInterface,
        budget: BudgetSourceInterface,
        gates: HumanGateRepositoryInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
    ) -> None:
        super().__init__(projects=projects, assets=assets, catalog=catalog, jobs=jobs, clock=clock)
        self._inventories = inventories
        self._prompts = prompts
        self._selector = selector
        self._spend = spend
        self._budget = budget
        self._gates = gates

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != MediaHandler.GENERATE_KIND:
            return Failure(FailureClass.VIBEY, f"expected {MediaHandler.GENERATE_KIND} job")
        parsed = MediaHandler._payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        config = await self._config(job.project_id)
        if isinstance(config, Failure):
            return config
        if not config.generate:
            return Success({"asset_id": asset_id, "skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        entry = None if inventory is None else MediaHandler.media_manifest(inventory).get(asset_id)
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
            return MediaHandler._settled(asset_id, record)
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
    ) -> MediaAssetRecord | Queue.Outcome:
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
                    kind=MediaHandler.NO_PROVIDER_GATE_KIND,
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
    ) -> Queue.Outcome | None:
        """`None` lets the submission proceed. A free asset never reaches the budget."""
        if CostEstimate(record.estimated_cost).is_free:
            return None
        budget = await self._budget.current(job.project_id, job.cycle)
        cap = budget.max_dollars
        gate = await self._gates.latest_for_job(job.id)
        if gate is not None and gate.answer is not None:
            granted = BuildVerifyHandler.granted_amount(gate.answer, "max_dollars")
            cap = granted if granted is not None else cap
        if cap is None:
            return Park(
                HumanGateRequest(
                    kind=MediaHandler.SPEND_GATE_KIND,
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
                    kind=MediaHandler.SPEND_GATE_KIND,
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
        provider: MediaProviderInterface,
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

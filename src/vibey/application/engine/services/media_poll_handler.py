# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import replace

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.media_provider_error import MediaProviderError
from vibey.application.engine.models.media_provider_unavailable import MediaProviderUnavailable
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services._media_handler_base import _MediaHandlerBase
from vibey.application.engine.services.interfaces.media_poll_handler_interface import (
    MediaPollHandlerInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_job import MediaJob
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict


class MediaPollHandler(_MediaHandlerBase, MediaPollHandlerInterface):
    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != MediaHandler.POLL_KIND:
            return Failure(FailureClass.VIBEY, f"expected {MediaHandler.POLL_KIND} job")
        parsed = MediaHandler._payload(job)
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
            return MediaHandler._settled(asset_id, record)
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

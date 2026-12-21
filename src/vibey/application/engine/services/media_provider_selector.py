# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.models.media_choice import MediaChoice
from vibey.application.engine.models.no_provider import NoProvider
from vibey.application.engine.services.interfaces.media_cursor_store_interface import (
    MediaCursorStoreInterface,
)
from vibey.application.engine.services.interfaces.media_provider_interface import (
    MediaProviderInterface,
)
from vibey.application.engine.services.interfaces.media_provider_selector_interface import (
    MediaProviderSelectorInterface,
)
from vibey.domain.engine.models.media_candidate import MediaCandidate
from vibey.domain.engine.models.media_provider_runtime import MediaProviderRuntime
from vibey.domain.engine.models.media_requirement import MediaRequirement
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.services.media import Media
from vibey.domain.engine.services.media_config import MediaConfig


class MediaProviderSelector(MediaProviderSelectorInterface):
    def __init__(self, *, cursors: MediaCursorStoreInterface) -> None:
        self._cursors = cursors

    async def choose(
        self,
        project_id: UUID,
        cycle: int,
        *,
        requirement: MediaRequirement,
        providers: Sequence[MediaProviderInterface],
        config: MediaConfig,
    ) -> MediaChoice:
        live = {p.descriptor.provider_id: await self._alive(p) for p in providers}
        runtimes = tuple(
            MediaProviderRuntime(p.descriptor, circuit_open=not live[p.descriptor.provider_id])
            for p in providers
        )
        pool = Media.eligible(runtimes, requirement=requirement)
        if not pool:
            revived = tuple(MediaProviderRuntime(r.descriptor) for r in runtimes)
            missing = (
                NoProvider.UNAVAILABLE
                if Media.eligible(revived, requirement=requirement)
                else NoProvider.NONE_DECLARED
            )
            return MediaChoice(None, missing)
        by_id = {p.descriptor.provider_id: p for p in providers}
        stored = await self._cursors.load(project_id, cycle, requirement.modality)
        ordered = sorted(r.descriptor.provider_id for r in pool)
        candidates = tuple(
            MediaCandidate(
                provider_id=provider_id,
                base_weight=config.weight_of(provider_id),
                current=stored.get(provider_id, 0),
                order=order,
            )
            for order, provider_id in enumerate(ordered)
        )
        try:
            selection = Media.select(candidates)
        except NoEligibleEngine:
            return MediaChoice(None, NoProvider.NONE_DECLARED)
        await self._cursors.save(
            project_id,
            cycle,
            requirement.modality,
            {c.provider_id: c.current for c in selection.candidates},
        )
        return MediaChoice(by_id[selection.provider_id])

    @staticmethod
    async def _alive(provider: MediaProviderInterface) -> bool:
        try:
            return await provider.is_available()
        except Exception:  # noqa: BLE001 - a probe that raises is a provider that is down
            return False

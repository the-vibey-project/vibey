# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which media provider takes the next asset of a modality (plan section 14.3).

Eligibility first (modality, format, references, region/consent, declared-paid, cost
ceiling, liveness), then the modality's own smooth-weighted-round-robin cursor over the
eligible set only. The cursor is persisted per ``(project, cycle, modality)`` and
advances only when a provider is actually chosen, so a modality with nothing eligible
leaves it where it was and no provider is starved inside its eligible set.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from vibey.application.engine.interfaces.media import MediaCursorStore, MediaProvider
from vibey.domain.engine.config import MediaConfig
from vibey.domain.engine.errors import NoEligibleEngine
from vibey.domain.engine.media import (
    MediaCandidate,
    MediaProviderRuntime,
    MediaRequirement,
    eligible,
    select,
)


class NoProvider(StrEnum):
    NONE_DECLARED = "none_declared"
    """No provider could ever serve the asset as declared: a person has to declare one."""
    UNAVAILABLE = "unavailable"
    """A provider is declared but none is reachable now: waiting may fix it."""


@dataclass(frozen=True, slots=True)
class MediaChoice:
    provider: MediaProvider | None
    missing: NoProvider | None = None


class MediaProviderSelector:
    def __init__(self, *, cursors: MediaCursorStore) -> None:
        self._cursors = cursors

    async def choose(
        self,
        project_id: UUID,
        cycle: int,
        *,
        requirement: MediaRequirement,
        providers: Sequence[MediaProvider],
        config: MediaConfig,
    ) -> MediaChoice:
        live = {p.descriptor.provider_id: await self._alive(p) for p in providers}
        runtimes = tuple(
            MediaProviderRuntime(p.descriptor, circuit_open=not live[p.descriptor.provider_id])
            for p in providers
        )
        pool = eligible(runtimes, requirement=requirement)
        if not pool:
            revived = tuple(MediaProviderRuntime(r.descriptor) for r in runtimes)
            missing = (
                NoProvider.UNAVAILABLE
                if eligible(revived, requirement=requirement)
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
            selection = select(candidates)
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
    async def _alive(provider: MediaProvider) -> bool:
        try:
            return await provider.is_available()
        except Exception:  # noqa: BLE001 - a probe that raises is a provider that is down
            return False

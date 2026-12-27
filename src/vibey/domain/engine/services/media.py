# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

from vibey.domain.engine.models.media_candidate import MediaCandidate
from vibey.domain.engine.models.media_provider_runtime import MediaProviderRuntime
from vibey.domain.engine.models.media_requirement import MediaRequirement
from vibey.domain.engine.models.media_selection import MediaSelection
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.services.interfaces.media_interface import MediaInterface


class Media(MediaInterface):
    """Media-provider capability discovery and per-modality rotation (M5 tasks
    5.9/5.10). Capability-based, not model-name-based: a provider advertises
    modalities, reference-input limits, output formats, region/data policy,
    retention, safety, cost, and whether generation is long-running, per
    phase-protocols.md's VISUAL_DESIGN media-generation section.

    The selection algorithm is nginx's Smooth Weighted Round Robin, the same one
    domain/rotation.py uses for engines -- reimplemented here rather than shared
    because the two rotate different identity types (EngineId vs. a provider id)
    and the two must be free to diverge (media has no capacity/circuit-breaker
    concept yet). The same module carries the immutable values the application's
    ``MediaProvider`` port speaks (request, job, artifact, cost, moderation, the
    persisted asset record); the port itself, the adapters and the generation jobs
    live in ``application/`` and ``infrastructure/media/``.
    """

    @staticmethod
    def eligible(
        runtimes: Sequence[MediaProviderRuntime], *, requirement: MediaRequirement
    ) -> tuple[MediaProviderRuntime, ...]:
        result = []
        for runtime in runtimes:
            descriptor = runtime.descriptor
            if runtime.circuit_open:
                continue
            if requirement.modality not in descriptor.modalities:
                continue
            if descriptor.external and not requirement.allow_external:
                continue
            if descriptor.cost_per_unit > 0 and not descriptor.declared_paid:
                continue
            if requirement.output_format is not None and (
                requirement.output_format not in descriptor.output_formats
            ):
                continue
            if requirement.reference_inputs > descriptor.reference_input_limit:
                continue
            if (
                requirement.max_cost_per_unit is not None
                and descriptor.cost_per_unit > requirement.max_cost_per_unit
            ):
                continue
            result.append(runtime)
        return tuple(result)

    @staticmethod
    def select(candidates: Sequence[MediaCandidate]) -> MediaSelection:
        """Smooth Weighted Round Robin over eligible providers for one modality.

        Each modality rotates independently: callers pass only the candidates for
        the modality being selected, with a cursor scoped to (project, modality).
        Requires unique provider_id per candidate, same precondition as
        rotation.select() and for the same reason -- duplicate weights would
        silently collide in the dict-keyed bump step below.
        """
        if not candidates:
            raise NoEligibleEngine("no media-provider candidates to select from")

        provider_ids = [c.provider_id for c in candidates]
        if len(set(provider_ids)) != len(provider_ids):
            raise ValueError("select() requires unique provider_id per candidate")

        if all(c.effective_weight == 0 for c in candidates):
            raise NoEligibleEngine("every media-provider candidate has effective_weight 0")

        total_weight = sum(c.effective_weight for c in candidates)
        bumped = {c.provider_id: c.current + c.effective_weight for c in candidates}

        winner = max(candidates, key=lambda c: (bumped[c.provider_id], -c.order))
        bumped[winner.provider_id] -= total_weight

        updated = tuple(replace(c, current=bumped[c.provider_id]) for c in candidates)
        return MediaSelection(provider_id=winner.provider_id, candidates=updated)

    @staticmethod
    def media_job_subject(
        *, visual_revision: int, asset_id: str, provider_id: str, prompt_digest: str
    ) -> str:
        """The idempotency identity of one generation: plan section 14.3's
        ``(project, cycle, visual_revision, asset_id, provider, prompt_digest)`` with the
        project and cycle supplied by ``idempotency_key`` around it."""
        return f"{visual_revision}:{asset_id}:{provider_id}:{prompt_digest}"

    @staticmethod
    def _whole(value: object) -> int:
        if type(value) is not int:
            raise ValueError(f"expected a whole number, got {value!r}")
        return value

    _ASSET_ID_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")

    @staticmethod
    def media_asset_id(screen_id: str, asset_key: str) -> str:
        """One asset's id across the whole inventory: the manifest key is only unique within
        its screen, so the id carries both, restricted to what is safe in a file name."""
        return f"{Media._ASSET_ID_UNSAFE.sub('-', screen_id)}.{Media._ASSET_ID_UNSAFE.sub('-', asset_key)}"

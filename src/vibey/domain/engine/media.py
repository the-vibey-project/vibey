# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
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

import hashlib
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from vibey.domain.engine.errors import NoEligibleEngine
from vibey.domain.engine.visual import MediaModality


@dataclass(frozen=True, slots=True)
class MediaProviderDescriptor:
    provider_id: str
    modalities: frozenset[MediaModality]
    reference_input_limit: int
    output_formats: frozenset[str]
    region: str
    retention_policy: str
    safety_policy: str
    cost_per_unit: float
    long_running: bool
    external: bool  # False: local/self-hosted, tried first. True: hosted fallback.
    declared_paid: bool = False
    """A human wrote a paid declaration for this provider (sub-doctrine 8.b). A provider
    with a cost and no declaration is never eligible, whatever else is true of it."""


@dataclass(frozen=True, slots=True)
class MediaRequirement:
    modality: MediaModality
    allow_external: bool = False
    max_cost_per_unit: float | None = None
    output_format: str | None = None
    reference_inputs: int = 0


@dataclass(frozen=True, slots=True)
class MediaProviderRuntime:
    descriptor: MediaProviderDescriptor
    circuit_open: bool = False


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


@dataclass(frozen=True, slots=True)
class MediaCandidate:
    provider_id: str
    base_weight: int
    current: int
    order: int

    @property
    def effective_weight(self) -> int:
        return max(0, self.base_weight)


@dataclass(frozen=True, slots=True)
class MediaSelection:
    provider_id: str
    candidates: tuple[MediaCandidate, ...]  # updated SWRR state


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


class MediaJobState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ModerationVerdict(StrEnum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"


class MediaAssetState(StrEnum):
    """Where one asset revision is. ``SELECTED`` pins the provider (so a replay never
    rotates again), and ``SUBMITTING`` is written before the provider is called, so a
    replay after a crash knows a submission may already exist."""

    SELECTED = "selected"
    SUBMITTING = "submitting"
    RUNNING = "running"
    READY = "ready"
    BLOCKED = "blocked"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class MediaGenerationRequest:
    asset_id: str
    modality: MediaModality
    prompt: str
    output_format: str | None = None
    reference_digests: tuple[str, ...] = ()

    @property
    def prompt_digest(self) -> str:
        return hashlib.sha256(self.prompt.encode()).hexdigest()

    def provider_key(self, *, revision: int, provider_id: str) -> str:
        """What a provider may de-duplicate a repeated submission on."""
        return media_job_subject(
            visual_revision=revision,
            asset_id=self.asset_id,
            provider_id=provider_id,
            prompt_digest=self.prompt_digest,
        )


@dataclass(frozen=True, slots=True)
class MediaJob:
    provider_id: str
    operation_id: str
    state: MediaJobState
    detail: str = ""
    asset_id: str = ""
    output_format: str = ""


@dataclass(frozen=True, slots=True)
class MediaArtifact:
    asset_id: str
    provider_id: str
    output_format: str
    content: bytes

    @property
    def size(self) -> int:
        return len(self.content)

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.content).hexdigest()


@dataclass(frozen=True, slots=True)
class CostEstimate:
    amount: float
    """US dollars. Never negative, never non-finite: a spend figure that cannot be added
    to a ledger is refused where it is made."""

    def __post_init__(self) -> None:
        if not math.isfinite(self.amount) or self.amount < 0:
            raise ValueError("a cost estimate must be a finite, non-negative amount")

    @property
    def is_free(self) -> bool:
        return self.amount == 0


@dataclass(frozen=True, slots=True)
class ModerationResult:
    verdict: ModerationVerdict
    reason: str = ""


def media_job_subject(
    *, visual_revision: int, asset_id: str, provider_id: str, prompt_digest: str
) -> str:
    """The idempotency identity of one generation: plan section 14.3's
    ``(project, cycle, visual_revision, asset_id, provider, prompt_digest)`` with the
    project and cycle supplied by ``idempotency_key`` around it."""
    return f"{visual_revision}:{asset_id}:{provider_id}:{prompt_digest}"


@dataclass(frozen=True, slots=True)
class MediaAssetRecord:
    """The persisted evidence for one asset revision (plan 14.4: provider/model, output,
    moderation, cost). Immutable; a regeneration is a new revision, never an overwrite."""

    asset_id: str
    revision: int
    provider_id: str
    prompt_digest: str
    state: MediaAssetState
    operation_id: str = ""
    estimated_cost: float = 0.0
    spend_recorded: bool = False
    artifact_digest: str = ""
    artifact_path: str = ""
    moderation: ModerationResult | None = None
    detail: str = ""

    def to_data(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "revision": self.revision,
            "provider_id": self.provider_id,
            "prompt_digest": self.prompt_digest,
            "state": self.state.value,
            "operation_id": self.operation_id,
            "estimated_cost": self.estimated_cost,
            "spend_recorded": self.spend_recorded,
            "artifact_digest": self.artifact_digest,
            "artifact_path": self.artifact_path,
            "moderation": (
                None
                if self.moderation is None
                else {"verdict": self.moderation.verdict.value, "reason": self.moderation.reason}
            ),
            "detail": self.detail,
        }

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MediaAssetRecord":
        """Read a stored record; a key this version does not know is ignored, and one
        that is missing or malformed is a ``ValueError``, never a guess."""
        try:
            moderation = data.get("moderation")
            return cls(
                asset_id=str(data["asset_id"]),
                revision=_whole(data["revision"]),
                provider_id=str(data["provider_id"]),
                prompt_digest=str(data["prompt_digest"]),
                state=MediaAssetState(str(data["state"])),
                operation_id=str(data.get("operation_id", "")),
                estimated_cost=float(data.get("estimated_cost", 0.0)),
                spend_recorded=bool(data.get("spend_recorded", False)),
                artifact_digest=str(data.get("artifact_digest", "")),
                artifact_path=str(data.get("artifact_path", "")),
                moderation=(
                    None
                    if moderation is None
                    else ModerationResult(
                        ModerationVerdict(str(moderation["verdict"])),
                        str(moderation.get("reason", "")),
                    )
                ),
                detail=str(data.get("detail", "")),
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"unreadable media asset record: {exc!r}") from exc


def _whole(value: object) -> int:
    if type(value) is not int:
        raise ValueError(f"expected a whole number, got {value!r}")
    return value


_ASSET_ID_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


def media_asset_id(screen_id: str, asset_key: str) -> str:
    """One asset's id across the whole inventory: the manifest key is only unique within
    its screen, so the id carries both, restricted to what is safe in a file name."""
    return f"{_ASSET_ID_UNSAFE.sub('-', screen_id)}.{_ASSET_ID_UNSAFE.sub('-', asset_key)}"

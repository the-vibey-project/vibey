# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Hermetic fakes for the media-provider port: no network, no keys, no files."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.media_provider_error import MediaProviderError
from vibey.application.engine.models.media_provider_unavailable import MediaProviderUnavailable
from vibey.domain.engine.models.cost_estimate import CostEstimate
from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.domain.engine.models.media_job import MediaJob
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.media_provider_descriptor import MediaProviderDescriptor
from vibey.domain.engine.models.moderation_result import ModerationResult
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.screen_surface import ScreenSurface
from vibey.domain.engine.models.surface_action import SurfaceAction
from vibey.domain.engine.services.budget_ledger import BudgetLedger
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest
from vibey.domain.engine.services.visual_inventory import VisualInventory

if TYPE_CHECKING:
    from vibey.application.engine.services.visual_asset_evidence import VisualAssetEvidence

NOW = datetime.now(UTC)


def inventory(*entries: MediaManifestEntry, screen: str = "home") -> VisualInventory:
    return VisualInventory(
        surfaces=(
            ScreenSurface(
                screen_id=screen,
                name=screen,
                action=SurfaceAction.CREATE,
                responsive_states=("mobile",),
                accessibility_requirements=("keyboard",),
                media_manifest=entries
                or (MediaManifestEntry("hero", MediaModality.IMAGE, "a red door"),),
            ),
        )
    )


def descriptor(provider_id: str = "fake", **overrides: object) -> MediaProviderDescriptor:
    values: dict[str, object] = {
        "provider_id": provider_id,
        "modalities": frozenset({MediaModality.IMAGE}),
        "reference_input_limit": 0,
        "output_formats": frozenset({"png"}),
        "region": "local",
        "retention_policy": "none",
        "safety_policy": "default",
        "cost_per_unit": 0.0,
        "long_running": False,
        "external": False,
    }
    values.update(overrides)
    return MediaProviderDescriptor(**values)  # type: ignore[arg-type]


@dataclass
class FakeProvider:
    descriptor: MediaProviderDescriptor = field(default_factory=descriptor)
    available: bool = True
    probe_raises: bool = False
    estimate: float = 0.0
    estimate_error: Exception | None = None
    generate_error: Exception | None = None
    submitted_state: MediaJobState = MediaJobState.SUCCEEDED
    poll_states: list[MediaJobState] = field(default_factory=list)
    poll_detail: str = ""
    poll_error: Exception | None = None
    content: bytes = b"\x89PNG-fake"
    verdict: ModerationVerdict = ModerationVerdict.ALLOWED
    generated: list[tuple[MediaGenerationRequest, str]] = field(default_factory=list)

    async def is_available(self) -> bool:
        if self.probe_raises:
            raise OSError("probe exploded")
        return self.available

    async def estimate_cost(self, request: MediaGenerationRequest) -> CostEstimate:
        if self.estimate_error is not None:
            raise self.estimate_error
        return CostEstimate(self.estimate)

    async def generate(self, request: MediaGenerationRequest, *, idempotency_key: str) -> MediaJob:
        if self.generate_error is not None:
            raise self.generate_error
        self.generated.append((request, idempotency_key))
        return MediaJob(
            self.descriptor.provider_id,
            f"op-{idempotency_key[:8]}",
            self.submitted_state,
            detail="submitted",
            asset_id=request.asset_id,
        )

    async def poll_or_resume(self, job: MediaJob) -> MediaJob:
        if self.poll_error is not None:
            raise self.poll_error
        state = self.poll_states.pop(0) if self.poll_states else MediaJobState.SUCCEEDED
        return replace(job, state=state, detail=self.poll_detail)

    async def download(self, job: MediaJob) -> MediaArtifact:
        return MediaArtifact(job.asset_id, job.provider_id, "png", self.content)

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult:
        return ModerationResult(self.verdict, "" if self.verdict.value == "allowed" else "nope")


class FakeCatalog:
    def __init__(self, *providers: FakeProvider) -> None:
        self.providers = providers

    def providers_for(self, config: MediaConfig) -> tuple[FakeProvider, ...]:
        return self.providers


class FakeAssets:
    def __init__(self) -> None:
        self.records: dict[tuple[UUID, int, str, int], MediaAssetRecord] = {}
        self.files: dict[tuple[UUID, int, int, str], MediaArtifact] = {}
        self.saves: list[MediaAssetRecord] = []
        self.write_error: Exception | None = None

    async def load(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaAssetRecord | None:
        return self.records.get((project_id, cycle, asset_id, revision))

    async def latest(self, project_id: UUID, cycle: int, asset_id: str) -> MediaAssetRecord | None:
        found = [
            record
            for (pid, cyc, aid, _), record in self.records.items()
            if (pid, cyc, aid) == (project_id, cycle, asset_id)
        ]
        return max(found, key=lambda record: record.revision, default=None)

    async def save(self, project_id: UUID, cycle: int, record: MediaAssetRecord) -> None:
        self.saves.append(record)
        self.records[(project_id, cycle, record.asset_id, record.revision)] = record

    async def write_artifact(
        self, project_id: UUID, cycle: int, revision: int, artifact: MediaArtifact
    ) -> str:
        if self.write_error is not None:
            raise self.write_error
        self.files[(project_id, cycle, revision, artifact.asset_id)] = artifact
        return (
            f".vibey/context/visual/assets/{artifact.asset_id}/{revision}/{artifact.asset_id}.png"
        )


class FakePrompts:
    def __init__(self) -> None:
        self.texts: dict[tuple[UUID, int, str, int], str] = {}

    async def load(self, project_id: UUID, cycle: int, asset_id: str, revision: int) -> str | None:
        return self.texts.get((project_id, cycle, asset_id, revision))

    async def save(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int, prompt: str
    ) -> str:
        key = (project_id, cycle, asset_id, revision)
        if self.texts.setdefault(key, prompt) != prompt:
            raise ValueError(f"{asset_id} r{revision} already has a different prompt")
        return f".vibey/context/visual/prompts/{asset_id}.md"


class FakeReviews:
    def __init__(self) -> None:
        self.decisions: dict[tuple[UUID, int, str, int], MediaDecisionRecord] = {}
        self.previews: dict[str, str] = {}
        self.review: str | None = None

    async def load_decision(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> MediaDecisionRecord | None:
        return self.decisions.get((project_id, cycle, asset_id, revision))

    async def save_decision(
        self, project_id: UUID, cycle: int, decision: MediaDecisionRecord
    ) -> bool:
        key = (project_id, cycle, decision.asset_id, decision.revision)
        existing = self.decisions.get(key)
        if existing is None:
            self.decisions[key] = decision
            return True
        if existing != decision:
            raise ValueError(f"{decision.asset_id} r{decision.revision} is already decided")
        return False

    async def write_preview(self, project_id: UUID, cycle: int, name: str, text: str) -> str:
        self.previews[name] = text
        return f".vibey/context/visual/previews/{name}.md"

    async def write_review(self, project_id: UUID, cycle: int, text: str) -> str:
        self.review = text
        return ".vibey/context/visual/visual-review.md"


class FakeCursors:
    def __init__(self) -> None:
        self.state: dict[tuple[UUID, int, MediaModality], dict[str, int]] = {}
        self.saves = 0

    async def load(
        self, project_id: UUID, cycle: int, modality: MediaModality
    ) -> Mapping[str, int]:
        return dict(self.state.get((project_id, cycle, modality), {}))

    async def save(
        self, project_id: UUID, cycle: int, modality: MediaModality, state: Mapping[str, int]
    ) -> None:
        self.saves += 1
        self.state[(project_id, cycle, modality)] = dict(state)


class FakeSpend:
    def __init__(self) -> None:
        self.entries: dict[str, float] = {}
        self.calls = 0

    async def record(
        self,
        project_id: UUID,
        cycle: int,
        *,
        key: str,
        dollars: float,
        asset_id: str,
        provider_id: str,
    ) -> None:
        self.calls += 1
        self.entries.setdefault(key, dollars)


class FakeBudget:
    def __init__(self, *, spent: float = 0.0, cap: float | None = None) -> None:
        self.ledger = BudgetLedger(
            turns_spent=0, dollars_spent=spent, max_turns=None, max_dollars=cap
        )

    async def current(self, project_id: UUID, cycle: int) -> BudgetLedger:
        return self.ledger


class FakeProjects:
    def __init__(self, project_id: UUID, config: Mapping[str, object] | None = None) -> None:
        self.project_id = project_id
        self.config: Mapping[str, object] = config or {}
        self.missing = False

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        if self.missing or project_id != self.project_id:
            return None
        return ProjectRecord(
            project_id=project_id,
            name="demo",
            repo_path=Path("/nonexistent"),
            phase=Phase.VISUAL_DESIGN,
            cycle=1,
            max_cycles=3,
            config=self.config,
            created_at=NOW,
            updated_at=NOW,
        )


class FakeInventories:
    def __init__(self, value: VisualInventory | None) -> None:
        self.value = value

    async def load(self, project_id: UUID, cycle: int) -> VisualInventory | None:
        return self.value


class FakeClock:
    def now(self) -> datetime:
        return NOW


class FakeGates:
    """Just `latest_for_job`: a gate the job raised, answered or not."""

    def __init__(self) -> None:
        self.answer: Mapping[str, object] | None = None
        self.exists = False

    async def latest_for_job(self, job_id: UUID, *, include_queue_gates: bool = False):  # type: ignore[no-untyped-def]
        if not self.exists:
            return None
        from vibey.application.engine.contracts.human_gate_record import HumanGateRecord

        return HumanGateRecord(
            gate_id=uuid4(),
            project_id=uuid4(),
            job_id=job_id,
            kind="budget_exhausted",
            prompt="",
            options=(),
            default_answer=None,
            answer=self.answer,
            raised_at=NOW,
            timeout_at=None,
            answered_at=NOW if self.answer is not None else None,
            answered_by="op" if self.answer is not None else None,
        )


UNAVAILABLE = MediaProviderUnavailable
REFUSED = MediaProviderError


def asset_evidence(
    assets: FakeAssets | None = None, reviews: FakeReviews | None = None
) -> "VisualAssetEvidence":
    """The visual-ready guard's asset evidence over in-memory stores."""
    from vibey.application.engine.services.media_review_state import MediaReviewState
    from vibey.application.engine.services.visual_asset_evidence import VisualAssetEvidence

    return VisualAssetEvidence(
        state=MediaReviewState(assets=assets or FakeAssets(), reviews=reviews or FakeReviews())
    )

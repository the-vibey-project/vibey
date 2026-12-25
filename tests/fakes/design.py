# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The design phase's ports in memory: what a model would say is scripted, specs are kept.

Each fake records what it was asked, so a test reads the conversation from the fake.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from uuid import UUID

from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.design_stage import DesignStage
from vibey.application.engine.models.research_result import ResearchResult
from vibey.application.engine.services.question_batch import QuestionBatch
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider


class InMemoryDesignSpecRepository:
    """Implements `DesignSpecRepositoryInterface` and `DesignSpecReaderInterface`."""

    def __init__(self, known_projects: set[UUID] | None = None) -> None:
        self._known = known_projects
        self.specs: dict[tuple[UUID, int], DesignSpec] = {}
        self.published: list[tuple[UUID, int, DesignSpec]] = []

    async def save(self, project_id: UUID, cycle: int, spec: DesignSpec) -> None:
        self._require(project_id)
        self.specs[(project_id, cycle)] = spec

    async def load(self, project_id: UUID, cycle: int) -> DesignSpec | None:
        self._require(project_id)
        return self.specs.get((project_id, cycle))

    async def publish(self, project_id: UUID, cycle: int, spec: DesignSpec) -> None:
        # No save first: the file repository publishes whatever it is handed.
        self._require(project_id)
        self.published.append((project_id, cycle, spec))

    def _require(self, project_id: UUID) -> None:
        if self._known is not None and project_id not in self._known:
            raise LookupError(f"unknown project {project_id}")


class ScriptedQuestionProvider:
    """Asks the batch scripted for a stage, and otherwise what production's script asks."""

    def __init__(self, batches: Mapping[DesignStage, QuestionBatch] | None = None) -> None:
        self._batches = dict(batches or {})
        self._default = ScriptedDesignProvider()
        self.asked: list[tuple[DesignStage, int]] = []

    async def batch(self, stage: DesignStage, prior_events: Sequence[DesignEvent]) -> QuestionBatch:
        self.asked.append((stage, len(prior_events)))
        if stage in self._batches:
            return self._batches[stage]
        return await self._default.batch(stage, prior_events)


class ScriptedResearchProvider:
    """Answers by topic, or refuses with `fail_with`."""

    def __init__(
        self,
        results: Mapping[str, ResearchResult] | None = None,
        *,
        default: Callable[[str], ResearchResult] | None = None,
        fail_with: BaseException | None = None,
    ) -> None:
        self._results = dict(results or {})
        self._default = default or (
            lambda topic: ResearchResult(topic, "https://example.test", "scripted")
        )
        self._fail_with = fail_with
        self.topics: list[str] = []

    async def research(self, topic: str) -> ResearchResult:
        self.topics.append(topic)
        if self._fail_with is not None:
            raise self._fail_with
        return self._results.get(topic) or self._default(topic)


class ScriptedContextualResearchProvider(ScriptedResearchProvider):
    """Also a `ContextualResearchProviderInterface`: records the context beside the topic."""

    def __init__(self) -> None:
        super().__init__()
        self.seen: list[tuple[str, str]] = []

    async def research_with_context(self, topic: str, context: str) -> ResearchResult:
        self.seen.append((topic, context))
        return self._default(topic)


class ScriptedSpecSynthesizer:
    """Returns the spec it was given, or raises `fail_with`; records what it was shown."""

    def __init__(self, spec: DesignSpec, *, fail_with: BaseException | None = None) -> None:
        self._spec = spec
        self._fail_with = fail_with
        self.inputs: list[tuple[DesignEvent, ...]] = []

    async def synthesize(self, events: Sequence[DesignEvent]) -> DesignSpec:
        self.inputs.append(tuple(events))
        if self._fail_with is not None:
            raise self._fail_with
        return self._spec

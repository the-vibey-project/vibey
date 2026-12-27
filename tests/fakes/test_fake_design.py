# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The design phase's fakes script what a model would say, and keep specs as the files do."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.design import (
    InMemoryDesignSpecRepository,
    ScriptedContextualResearchProvider,
    ScriptedQuestionProvider,
    ScriptedResearchProvider,
    ScriptedSpecSynthesizer,
)
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.models.design_stage import DesignStage
from vibey.application.engine.models.research_result import ResearchResult
from vibey.application.engine.services.question_batch import QuestionBatch
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.infrastructure.engine.repositories.file_design_spec_repository import (
    FileDesignSpecRepository,
)
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider

SPEC = DesignSpec("a thing", (), (), (), (), "done")


async def test_spec_repository_round_trips_and_records_publication() -> None:
    specs, project = InMemoryDesignSpecRepository(), uuid4()
    assert await specs.load(project, 1) is None

    await specs.publish(project, 1, SPEC)  # as the file repository: no save needed first
    await specs.save(project, 1, DesignSpec("old", (), (), (), (), ""))
    await specs.save(project, 1, SPEC)

    assert await specs.load(project, 1) == SPEC
    assert specs.published == [(project, 1, SPEC)]


async def test_spec_repository_rejects_an_unknown_project_when_told_the_projects() -> None:
    specs, unknown = InMemoryDesignSpecRepository(known_projects={uuid4()}), uuid4()

    for call in (
        specs.save(unknown, 1, SPEC),
        specs.load(unknown, 1),
        specs.publish(unknown, 1, 1),
    ):
        with pytest.raises(LookupError, match=f"unknown project {unknown}"):
            await call


async def test_question_provider_scripts_a_stage_and_defaults_to_production() -> None:
    first, second = DesignStage.CONTEXT_FREE, tuple(DesignStage)[1]
    scripted = QuestionBatch(first, ())
    provider = ScriptedQuestionProvider({first: scripted})

    assert await provider.batch(first, []) is scripted
    assert await provider.batch(second, []) == await ScriptedDesignProvider().batch(second, [])
    assert provider.asked == [(first, 0), (second, 0)]


async def test_research_provider_answers_refuses_and_records_the_topic() -> None:
    known = ResearchResult("t", "s", "c")
    provider = ScriptedResearchProvider({"known": known})

    assert await provider.research("known") is known
    assert (await provider.research("other")).title == "other"
    with pytest.raises(OSError):
        await ScriptedResearchProvider(fail_with=OSError()).research("known")
    assert provider.topics == ["known", "other"]


async def test_a_contextual_provider_records_the_context_it_was_given() -> None:
    provider = ScriptedContextualResearchProvider()

    result = await provider.research_with_context("prior-art", "Build it.")

    assert result.title == "prior-art"
    assert (provider.seen, provider.topics) == ([("prior-art", "Build it.")], [])


async def test_synthesizer_returns_or_raises_as_scripted() -> None:
    working = ScriptedSpecSynthesizer(SPEC)
    assert await working.synthesize([]) is SPEC
    assert working.inputs == [()]

    failing = ScriptedSpecSynthesizer(SPEC, fail_with=ValueError("no"))
    with pytest.raises(ValueError, match="no"):
        await failing.synthesize([])
    assert failing.inputs == [()]


async def test_file_spec_repository_runs_over_the_in_memory_projects(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    project = await projects.create("p", tmp_path, max_cycles=3, config={})
    specs = FileDesignSpecRepository(projects)

    await specs.save(project.project_id, 1, SPEC)

    assert await specs.load(project.project_id, 1) == SPEC


async def test_the_ledger_fake_fails_the_next_read_when_told_to() -> None:
    ledger = InMemoryLedgerRepository(None)
    ledger.fail_next_read(OSError("gone"))

    with pytest.raises(OSError, match="gone"):
        await ledger.all_for_project(uuid4())
    assert await ledger.all_for_project(uuid4()) == ()

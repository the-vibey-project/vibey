# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from tests.application.fakes import make_job
from tests.fakes.design import InMemoryDesignSpecRepository, ScriptedSpecSynthesizer
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.design_spec_handler import DesignSpecHandler
from vibey.application.engine.services.design_synthesize_handler import DesignSynthesizeHandler
from vibey.application.engine.services.research_gap_records import ResearchGapRecords
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.research_gap import ResearchGap
from vibey.infrastructure.engine.repositories.postgres_design_ledger import PostgresDesignLedger


def spec() -> DesignSpec:
    return DesignSpec(
        "Ship the design",
        (),
        (),
        (AcceptanceCriterion("AC-1", "an idea", "accepted", "build starts", "guard allows"),),
        (),
        "one accepted criterion",
    )


def _design() -> PostgresDesignLedger:
    return LedgerViews.design(InMemoryLedgerRepository(None))


async def test_synthesize_saves_a_buildable_spec() -> None:
    job = replace(make_job(uuid4()), kind="design.synthesize")
    specs = InMemoryDesignSpecRepository()
    outcome = await DesignSynthesizeHandler(
        ledger=_design(), synthesizer=ScriptedSpecSynthesizer(spec()), specs=specs
    ).handle(job)
    assert isinstance(outcome, Success)
    assert specs.specs[(job.project_id, job.cycle)] == spec()


async def test_synthesize_states_every_gap_the_ledger_recorded_whatever_the_model_wrote() -> None:
    """The gaps come from the ledger, not the synthesizer: a model that says nothing about
    an unresearched topic cannot make the spec silent about it."""
    now = datetime(2026, 9, 29, tzinfo=UTC)
    gap = ResearchGap("prior-art", "a local model has no web access.")
    specs = InMemoryDesignSpecRepository()
    job = replace(make_job(uuid4()), kind="design.synthesize")
    assert job.cycle == 1
    ledger = _design()
    records = ResearchGapRecords.research_gap_records()
    for event in (
        records.event(gap, now=now, cycle=1),
        records.event(ResearchGap("libraries", "cycle two"), now=now, cycle=2),
    ):
        await ledger.append(job.project_id, job.cycle, job.id, None, event)

    outcome = await DesignSynthesizeHandler(
        ledger=ledger, synthesizer=ScriptedSpecSynthesizer(spec()), specs=specs
    ).handle(job)

    assert outcome == Success({"acceptance_criteria": 1, "research_gaps": ["prior-art"]})
    assert specs.specs[(job.project_id, job.cycle)] == replace(spec(), research_gaps=(gap,))


async def test_synthesize_rejects_wrong_kind_and_unbuildable_result() -> None:
    specs = InMemoryDesignSpecRepository()
    handler = DesignSynthesizeHandler(
        ledger=_design(),
        synthesizer=ScriptedSpecSynthesizer(DesignSpec("", (), (), (), (), "")),
        specs=specs,
    )
    assert await handler.handle(make_job(uuid4())) == Failure(
        FailureClass.VIBEY, "expected design.synthesize job"
    )
    outcome = await handler.handle(replace(make_job(uuid4()), kind="design.synthesize"))
    assert isinstance(outcome, Failure)
    assert outcome.failure_class is FailureClass.WORK


async def test_spec_handler_publishes_saved_buildable_spec() -> None:
    job = replace(make_job(uuid4()), kind="design.spec")
    specs = InMemoryDesignSpecRepository()
    await specs.save(job.project_id, job.cycle, spec())
    outcome = await DesignSpecHandler(specs=specs).handle(job)
    assert isinstance(outcome, Success)
    assert specs.published == [(job.project_id, job.cycle, spec())]


async def test_spec_handler_rejects_wrong_kind_and_missing_spec() -> None:
    handler = DesignSpecHandler(specs=InMemoryDesignSpecRepository())
    assert await handler.handle(make_job(uuid4())) == Failure(
        FailureClass.VIBEY, "expected design.spec job"
    )
    missing = await handler.handle(replace(make_job(uuid4()), kind="design.spec"))
    assert missing == Failure(FailureClass.WORK, "no synthesized design spec exists")

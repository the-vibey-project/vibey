# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sending a BUILD plan back: the spec carries the notes into the next cycle."""

from dataclasses import replace
from typing import Any
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import make_job
from tests.application.test_build_decompose_handler import spec
from vibey.application.engine.services.build_replan import BuildReplan
from vibey.domain.engine.services.design_spec import DesignSpec


class _Specs:
    def __init__(self, value: DesignSpec | None) -> None:
        self.value = value
        self.saved: list[tuple[int, DesignSpec]] = []

    async def load(self, project_id: UUID, cycle: int) -> DesignSpec | None:
        return self.value

    async def save(self, project_id: UUID, cycle: int, value: DesignSpec) -> None:
        self.saved.append((cycle, value))


class _Store:
    def __init__(self) -> None:
        self.asked: list[dict[str, Any]] = []

    async def plan_again(self, project_id: UUID, **asked: Any) -> tuple[str, ...]:
        self.asked.append(asked)
        return ()


@pytest.mark.parametrize(("notes", "added"), [("screens are in app/", 1), ("", 0)])
async def test_the_next_cycle_is_planned_from_the_spec_and_the_notes(
    notes: str, added: int
) -> None:
    job = replace(make_job(uuid4()), kind="build.plan_review")
    specs, store = _Specs(spec()), _Store()

    blockers = await BuildReplan(store=store, specs=specs).replan(  # type: ignore[arg-type]
        job, notes=notes, by="adam"
    )

    assert blockers == ()
    ((cycle, saved),) = specs.saved
    assert cycle == job.cycle + 1 and len(saved.constraints) == added
    assert not added or notes in saved.hard_constraints()[0]
    assert store.asked == [
        {"cycle": job.cycle, "keep_job_id": job.id, "notes": notes, "by": "adam"}
    ]


async def test_without_an_accepted_spec_nothing_is_planned_again() -> None:
    store = _Store()

    blockers = await BuildReplan(store=store, specs=_Specs(None)).replan(  # type: ignore[arg-type]
        make_job(uuid4()), notes="", by="adam"
    )

    assert "no accepted design spec" in blockers[0]
    assert store.asked == []

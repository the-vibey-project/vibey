# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composition root gives DESIGN research the corpus only when `[design.corpus]` asks."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryMeasurements
from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.corpus_mode import CorpusMode


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 12, 27, tzinfo=UTC)


async def test_shadow_mode_composes_a_recorder_over_the_declared_index(tmp_path: Path) -> None:
    repository = InMemoryLedgerRepository(None)
    index = tmp_path / "declared.sqlite3"
    resources = SimpleNamespace(
        design_ledger=LedgerViews.design(repository),
        design_corpus=CorpusConfig(mode=CorpusMode.SHADOW, index=str(index)),
    )

    recorder = BootstrapSupport._corpus_shadow(resources, FixedClock())
    assert recorder is not None
    job = SimpleNamespace(project_id=uuid4(), cycle=1, id=uuid4())
    await recorder.record(job, "prior-art")  # type: ignore[arg-type]

    (event,) = repository.events
    assert event.payload["status"] == "error" and str(index) in str(event.payload["detail"])


def test_a_measurement_port_gives_the_recorder_a_meter(tmp_path: Path) -> None:
    resources = SimpleNamespace(
        design_ledger=LedgerViews.design(InMemoryLedgerRepository(None)),
        design_corpus=CorpusConfig(mode=CorpusMode.SHADOW, index=str(tmp_path / "i.sqlite3")),
        measurements=InMemoryMeasurements(),
    )

    recorder = BootstrapSupport._corpus_shadow(resources, FixedClock())

    assert isinstance(recorder._meter, CorpusMeter)


def test_off_is_the_default_and_composes_nothing() -> None:
    assert BootstrapSupport._corpus_shadow(SimpleNamespace(), FixedClock()) is None

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every skip store keeps the first record for a repository and finds it again (#842)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fakes.skip_store import InMemorySkipStore
from vibey.application.explorer.services.interfaces.skip_store_interface import SkipStoreInterface
from vibey.domain.explorer.models.skip_record import SkipRecord
from vibey.infrastructure.explorer.repositories.jsonl_skip_store import JsonlSkipStore

WHEN = datetime(2026, 9, 1, tzinfo=UTC)
URL = "https://codeberg.org/o/r/issues/7"


def _record(repository: str = "o/r", reason: str = "declines") -> SkipRecord:
    return SkipRecord(repository, reason, WHEN, URL)


@pytest.fixture(params=["memory", "jsonl"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> SkipStoreInterface:
    if request.param == "memory":
        return InMemorySkipStore()
    return JsonlSkipStore(tmp_path / "nested" / "skips.jsonl")


def test_the_first_record_for_a_repository_wins(store: SkipStoreInterface) -> None:
    assert store.get("o/r") is None

    store.append(_record(reason="first"))
    store.append(_record(reason="second"))
    store.append(_record("other/repo"))

    assert store.get("o/r") == _record(reason="first")
    assert store.get("O/R") == _record(reason="first")
    assert store.get("o/absent") is None

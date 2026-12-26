# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A project that declines machine contributions is skipped once and recorded forever (#842)."""

from datetime import UTC, datetime

import pytest

from tests.fakes.skip_store import InMemorySkipStore
from tests.fakes.system import FakeClock
from vibey.application.explorer.services.interfaces.skip_registry_interface import (
    SkipRegistryInterface,
)
from vibey.application.explorer.services.skip_registry import SkipRegistry
from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind
from vibey.domain.explorer.models.candidate import Candidate
from vibey.domain.explorer.models.policy_verdict import PolicyVerdict
from vibey.domain.explorer.models.skip_record import SkipRecord

WHEN = datetime(2026, 9, 1, tzinfo=UTC)
URL = "https://codeberg.org/o/r/issues/7"
REASON = "the project's contribution policy declines machine-authored contributions"


def _candidate(repository: str = "o/r") -> Candidate:
    return Candidate(URL, IntakeSourceKind.FORGE_ISSUE, "t", "a", repository=repository)


def _registry(store: InMemorySkipStore) -> SkipRegistry:
    return SkipRegistry(store, clock=FakeClock(WHEN))


def test_a_declining_project_is_skipped_and_recorded() -> None:
    store = InMemorySkipStore()
    registry = _registry(store)

    assert not registry.apply(_candidate(), PolicyVerdict.DECLINES)

    assert isinstance(registry, SkipRegistryInterface)
    assert store.records == [SkipRecord("o/r", REASON, WHEN, URL)]
    assert registry.is_skipped("o/r")


def test_a_recorded_skip_is_never_re_evaluated() -> None:
    store = InMemorySkipStore()
    _registry(store).apply(_candidate(), PolicyVerdict.DECLINES)

    again = [_registry(store).apply(_candidate("O/R"), verdict) for verdict in PolicyVerdict]

    assert again == [False, False, False]
    assert len(store.records) == 1


@pytest.mark.parametrize("verdict", [PolicyVerdict.ALLOWS, PolicyVerdict.UNKNOWN])
def test_allowed_and_unknown_policies_proceed(verdict: PolicyVerdict) -> None:
    store = InMemorySkipStore()

    assert _registry(store).apply(_candidate(), verdict)
    assert _registry(store).apply(_candidate(repository=""), verdict)
    assert store.records == []


def test_a_skip_needs_a_repository() -> None:
    store = InMemorySkipStore()

    with pytest.raises(ValueError) as refused:
        _registry(store).apply(_candidate(repository=""), PolicyVerdict.DECLINES)

    assert str(refused.value) == "a skip needs the candidate's repository"
    assert store.records == []

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The family's bounded memo: least recently used out first, never past its expiry."""

import pytest

from vibey.infrastructure.bootstrap.models.memo_stats import MemoStats
from vibey.infrastructure.bootstrap.services.bounded_ttl_memo import BoundedTtlMemo
from vibey.infrastructure.bootstrap.services.interfaces.bounded_ttl_memo_interface import (
    BoundedTtlMemoInterface,
)


class FakeMonotonic:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_least_recently_used_is_evicted_first() -> None:
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(2)
    memo.put("a", 1)
    memo.put("b", 2)
    assert memo.get("a") == 1

    memo.put("c", 3)

    assert (memo.get("a"), memo.get("b"), memo.get("c")) == (1, None, 3)
    assert memo.stats().evictions == 1


def test_putting_an_existing_key_makes_it_the_most_recent_without_evicting() -> None:
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(2)
    memo.put("a", 1)
    memo.put("b", 2)

    memo.put("a", 10)
    memo.put("c", 3)

    assert (memo.get("a"), memo.get("b")) == (10, None)


def test_expiry_follows_the_injected_clock() -> None:
    clock = FakeMonotonic()
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(4, clock=clock)
    memo.put("a", 1, ttl_seconds=1.0)

    clock.advance(0.5)
    assert memo.get("a") == 1
    clock.advance(0.5)

    assert memo.get("a") is None
    assert len(memo) == 0


def test_zero_capacity_stores_nothing() -> None:
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(0)
    memo.put("a", 1)

    assert (memo.get("a"), len(memo), memo.stats().evictions) == (None, 0, 0)


@pytest.mark.parametrize("ttl", [0, -1.0])
def test_non_positive_ttl_removes_the_key(ttl: float) -> None:
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(4)
    memo.put("a", 1)

    memo.put("a", 2, ttl_seconds=ttl)
    memo.put("b", 2, ttl_seconds=ttl)

    assert (memo.get("a"), memo.get("b"), len(memo)) == (None, None, 0)


def test_stats_count_hits_misses_and_evictions() -> None:
    clock = FakeMonotonic()
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(1, clock=clock)
    memo.put("a", 1)
    memo.put("b", 2, ttl_seconds=1.0)
    memo.get("b")
    memo.get("a")
    clock.advance(1.0)
    memo.get("b")

    assert memo.stats() == MemoStats(hits=1, misses=2, evictions=1, size=0)


def test_delete_and_clear() -> None:
    memo: BoundedTtlMemo[str, int] = BoundedTtlMemo(4)
    memo.put("a", 1)
    memo.put("b", 2)

    memo.delete("a")
    memo.delete("absent")
    assert len(memo) == 1
    memo.clear()

    assert len(memo) == 0


def test_negative_capacity_is_refused() -> None:
    with pytest.raises(ValueError, match="max_entries must be >= 0"):
        BoundedTtlMemo(-1)


def test_memo_satisfies_its_interface() -> None:
    assert isinstance(BoundedTtlMemo(1), BoundedTtlMemoInterface)

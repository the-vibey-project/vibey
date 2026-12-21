# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`VIBEY_SHARD`: the shards of a run together hold every collected test, once (ADR-0120).

Checks are module-level functions: pytest collects functions (ADR-0016 permits it).
"""

from dataclasses import dataclass

import pytest

from tests.support.shard_selection import ShardSelection


@dataclass(frozen=True)
class Item:
    nodeid: str


class Hook:
    def __init__(self) -> None:
        self.deselected: list[Item] = []

    def pytest_deselected(self, items: list[Item]) -> None:
        self.deselected.extend(items)


ITEMS = [Item(f"tests/test_{name}.py::test_{n}") for name in "abcdefg" for n in range(3)]


def chosen(spec: str) -> tuple[list[Item], list[Item]]:
    hook, items = Hook(), list(ITEMS)
    ShardSelection(spec).apply(items, hook)
    return items, hook.deselected


@pytest.mark.parametrize("count", [1, 2, 4])
def test_the_shards_partition_the_tests(count: int) -> None:
    kept = [item for index in range(1, count + 1) for item in chosen(f"{index}/{count}")[0]]
    assert sorted(kept, key=lambda i: i.nodeid) == sorted(ITEMS, key=lambda i: i.nodeid)


def test_a_file_stays_whole_and_the_rest_is_reported_deselected() -> None:
    kept, deselected = chosen("1/3")
    files = {item.nodeid.partition("::")[0] for item in kept}
    assert kept == [i for i in ITEMS if i.nodeid.partition("::")[0] in files]
    assert kept and deselected and not set(kept) & set(deselected)


def test_unset_is_the_whole_run() -> None:
    assert chosen("") == (ITEMS, [])


def test_a_bad_spec_is_refused_rather_than_selecting_nothing() -> None:
    with pytest.raises(ValueError, match="shard"):
        chosen("5/4")


def test_the_shard_is_taken_out_of_the_environment_so_a_nested_run_is_whole() -> None:
    # A test that starts its own pytest passes the environment on. Sharded again, that child
    # deselects the one test it was asked for and exits 5.
    environ = {"VIBEY_SHARD": "2/3", "OTHER": "kept"}
    hook, items = Hook(), list(ITEMS)
    ShardSelection.take(environ).apply(items, hook)
    assert items == chosen("2/3")[0]
    assert environ == {"OTHER": "kept"}
    assert ShardSelection.take(environ).apply(items, hook) is None and items == chosen("2/3")[0]

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Splitting one test run into shards: every file in exactly one shard, balanced by weight."""

from __future__ import annotations

import pytest

from vibey.infrastructure.gh.services.shard_planner import ShardPlanner

WEIGHTS = {"a": 10, "b": 9, "c": 5, "d": 4, "e": 1, "f": 1}


def test_every_file_lands_in_exactly_one_shard() -> None:
    planner = ShardPlanner()
    shards = [planner.select(WEIGHTS, index, 3) for index in (1, 2, 3)]
    assert sorted(name for shard in shards for name in shard) == sorted(WEIGHTS)


def test_the_heaviest_files_are_spread_and_the_loads_are_close() -> None:
    planner = ShardPlanner()
    loads = [sum(WEIGHTS[name] for name in planner.select(WEIGHTS, i, 3)) for i in (1, 2, 3)]
    assert max(loads) - min(loads) <= 1


def test_the_plan_does_not_depend_on_the_order_the_files_arrive_in() -> None:
    planner = ShardPlanner()
    backwards = dict(reversed(list(WEIGHTS.items())))
    assert planner.select(WEIGHTS, 2, 3) == planner.select(backwards, 2, 3)


@pytest.mark.parametrize("spec", ["1/1", "3/4"])
def test_a_spec_is_read_as_index_and_count(spec: str) -> None:
    index, count = spec.split("/")
    assert ShardPlanner().parse(spec) == (int(index), int(count))


@pytest.mark.parametrize("spec", ["0/4", "5/4", "1", "a/b", "1/0", "1/2/3"])
def test_a_bad_spec_is_refused_rather_than_running_nothing(spec: str) -> None:
    with pytest.raises(ValueError, match="shard"):
        ShardPlanner().parse(spec)


def test_an_unset_spec_is_the_whole_run() -> None:
    assert ShardPlanner().parse("") == (1, 1)

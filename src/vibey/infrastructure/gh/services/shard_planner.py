# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Split one test run across several runners, deterministically.

Whole files move together, so module fixtures and `xdist_group` marks stay on one runner.
Files are placed heaviest first onto the lightest shard (the longest-processing-time rule),
ties broken by name, so every runner that collects the same tree computes the same split
without talking to the others.
"""

from __future__ import annotations

from collections.abc import Mapping

from vibey.infrastructure.gh.services.interfaces.shard_planner_interface import (
    ShardPlannerInterface,
)


class ShardPlanner(ShardPlannerInterface):
    """Implements `ShardPlannerInterface`."""

    def parse(self, spec: str) -> tuple[int, int]:
        """`<index>/<count>`, 1-based; unset is the whole run. A bad spec raises, because a
        shard that silently selected nothing would report success."""
        if not spec:
            return 1, 1
        parts = spec.split("/")
        if len(parts) == 2 and all(part.isdigit() for part in parts):
            index, count = int(parts[0]), int(parts[1])
            if 1 <= index <= count:
                return index, count
        raise ValueError(f"the shard {spec!r} is not <index>/<count> with 1 <= index <= count")

    def select(self, weights: Mapping[str, int], index: int, count: int) -> frozenset[str]:
        loads = [0] * count
        shards: list[list[str]] = [[] for _ in range(count)]
        for name, weight in sorted(weights.items(), key=lambda item: (-item[1], item[0])):
            lightest = loads.index(min(loads))
            loads[lightest] += weight
            shards[lightest].append(name)
        return frozenset(shards[index - 1])

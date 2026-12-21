# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Keep one shard of a test run (`VIBEY_SHARD=<index>/<count>`, ADR-0120).

CI splits the suite over runners with it. Whole files are kept together, weighted by how many
tests each holds, and every runner computes the same split from the same collection.
"""

from collections.abc import MutableMapping
from typing import Any

from vibey.infrastructure.gh.services.shard_planner import ShardPlanner


class ShardSelection:
    """Narrows collected items to one shard; an unset shard keeps them all."""

    def __init__(self, spec: str, planner: ShardPlanner | None = None) -> None:
        self._planner = planner or ShardPlanner()
        self._index, self._count = self._planner.parse(spec)

    @classmethod
    def take(cls, environ: MutableMapping[str, str]) -> "ShardSelection":
        """The run's shard, removed from `environ`: a pytest that a test starts runs whole."""
        return cls(environ.pop("VIBEY_SHARD", ""))

    def apply(self, items: list[Any], hook: Any) -> None:
        if self._count == 1:
            return
        weights: dict[str, int] = {}
        for item in items:
            path = item.nodeid.partition("::")[0]
            weights[path] = weights.get(path, 0) + 1
        mine = self._planner.select(weights, self._index, self._count)
        kept = [item for item in items if item.nodeid.partition("::")[0] in mine]
        hook.pytest_deselected(items=[item for item in items if item not in kept])
        items[:] = kept

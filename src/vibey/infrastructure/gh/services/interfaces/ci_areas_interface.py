# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.area_decision import AreaDecision


@runtime_checkable
class CiAreasInterface(Protocol):
    """Decides, from declared maps only, which CI work a change can affect.

    A skipped required check counts as passing on GitHub, so every method fails SAFE: where it
    cannot tell, the answer is the full tier, never a skip.
    """

    def gate(self, event: str, base_ref: str) -> tuple[str, ...]:
        """Why this event runs the full tier whatever the diff says; empty when the diff decides."""
        ...

    def classify(self, paths: Sequence[str], *, event: str, base_ref: str) -> AreaDecision:
        """The areas, tier and owners of `paths` (repository-relative, `/`-separated)."""
        ...

    def unmapped(self, paths: Sequence[str]) -> list[str]:
        """The paths no area claims and the always-full list does not cover (a config defect)."""
        ...

    def full_decision(self, *reasons: str) -> AreaDecision:
        """The all-full decision: every declared area, `full`, with the reasons given."""
        ...

    @property
    def skip_unchanged_events(self) -> tuple[str, ...]:
        """The events that may skip when their commit is the last green run's (`[events]
        skip_unchanged`); never one whose checks gate a merge, which is refused at load."""
        ...

    def unchanged(self, event: str, head: str, last_green: str) -> tuple[str, ...]:
        """Why this run may skip -- `event` may skip and `head` IS `last_green`, both full
        commit ids -- or empty, which runs it. A position in the data, never a timestamp."""
        ...

    def skip_decision(self, *reasons: str) -> AreaDecision:
        """The skip decision: no area, no row, not `full`, tier `skip`, with the reasons given."""
        ...

    def rows(self, job: str, tier: str) -> list[dict[str, Any]]:
        """Every row `job` declares at `tier` (`full` or `pr`); an unknown job or tier raises."""
        ...

    def matrix(self, job: str, decision: AreaDecision) -> Mapping[str, Any]:
        """The `strategy.matrix` for `job`: `{"include": rows}`, empty when no row must run."""
        ...

    def outputs(self, decision: AreaDecision) -> dict[str, str]:
        """The `$GITHUB_OUTPUT` pairs for `decision`, in the order they are printed.

        A full decision prints every declared area, whatever made it full."""
        ...

    def dependencies(self, job: str) -> dict[str, set[str]]:
        """Package -> the packages its rows install from the tree, derived from `install`."""
        ...

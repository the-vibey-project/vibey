# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.built_case import BuiltCase
    from vibey.infrastructure.gh.models.canary_floor import CanaryFloor


@runtime_checkable
class CanaryScorerInterface(Protocol):
    """Scores each review, and the measurement they make together."""

    def score(
        self,
        built: BuiltCase,
        keywords: Sequence[str],
        verdict: Mapping[str, Any] | None,
        *,
        code: str,
        seconds: float = ...,
        attempts: int = ...,
        parts: int = ...,
        reason: str = ...,
    ) -> Any:
        """One case's outcome: `verdict` None is NO_VERDICT, whatever `code` says."""
        ...

    def summarize(self, results: Sequence[Any], classes: Sequence[str], z: float) -> dict[str, Any]:
        """Recall, the lenient location-only recall, the false-positive rate -- each with
        its Wilson interval -- the no-verdict count by code, and recall per class."""
        ...

    def meets(self, summary: Mapping[str, Any], floor: CanaryFloor) -> tuple[bool, list[str]]:
        """Whether a summary clears the floor's two bounds, and every reason it does not."""
        ...

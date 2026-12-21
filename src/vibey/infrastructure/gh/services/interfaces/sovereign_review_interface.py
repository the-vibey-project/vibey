# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.diff_part import DiffPart


@runtime_checkable
class SovereignReviewInterface(Protocol):
    """One review of one diff: a single request when it fits, bounded parts when not."""

    def room(self, documents: Mapping[str, str], *, part: bool) -> int:
        """How many characters of diff one request can carry beside everything else it
        sends, `documents` and -- for a part -- the part note included."""
        ...

    def fit_sources(
        self,
        diff: str,
        sources: Mapping[str, str],
        *,
        documents: Mapping[str, str],
        cut: Sequence[str] = ...,
        dropped: Sequence[str] = ...,
        part: tuple[int, int] | None = ...,
    ) -> tuple[dict[str, str], list[str], list[str]]:
        """The reference `sources` trimmed to what one request leaves beside everything
        else it sends, never past the declared limit: `(kept, cut, dropped)`. Empty, with
        nothing named, when not even their rules and note would fit."""
        ...

    @staticmethod
    def seen(
        self, sources: Mapping[str, str], kept: Mapping[str, str], cut: Sequence[str]
    ) -> dict[str, list[str]]:
        """What a request was shown of `sources`: `sources`, `sources_cut`, and every one
        not shown as `sources_dropped`."""
        ...

    def plan(self, diff: str, documents: Mapping[str, str]) -> Sequence[DiffPart] | None:
        """The parts `diff` is reviewed in, or None when the single request answers more
        honestly; `ReviewRefused` when neither can review it whole."""
        ...

    def run(self, diff: str) -> tuple[dict[str, Any], dict[str, Any], Any]:
        """`(verdict, shown, report)`: the composed verdict, what a whole review was shown
        (`kept`, `cut`, `dropped`), and how many parts and attempts it took."""
        ...

    def compose(
        self, parts: Sequence[DiffPart], answers: Sequence[Mapping[str, Any]]
    ) -> dict[str, Any]:
        """One verdict from every part's: a boolean holds only when exactly `true` in every
        part, lists are joined in order, each part's text is kept under its number, and
        `review_parts` records what each part carried and answered."""
        ...

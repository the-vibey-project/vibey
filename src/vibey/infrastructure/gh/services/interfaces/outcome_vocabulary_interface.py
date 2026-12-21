# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams that say, in a closed vocabulary, why a review did or did not produce a verdict.

`PR review / gate` used to explain itself only in prose: a sentence in a check run, a line
in a job log. Nobody could count why reviews were skipped, because every reason was worded
where it happened. These declare the vocabulary every lane decision and every no-verdict
reason is recorded in, and the read-only reader that tabulates those records over the last
runs of the review workflow. `vibey.infrastructure.gh.services.review_outcome` supplies both.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class OutcomeVocabularyInterface(Protocol):
    """The closed set of lane decisions, verdicts and outcome codes, each described."""

    lanes: Mapping[str, str]

    verdicts: tuple[str, ...]

    codes: Mapping[str, str]

    def describe(self, code: str) -> str:
        """What `code` means, or a statement that it is not in the vocabulary -- never a
        guess at what it might have meant."""
        ...

    def problems(self, record: Mapping[str, Any]) -> list[str]:
        """Why `record` is not a well-formed review record, one line each; empty when it is.

        A code, lane or verdict outside the vocabulary is a problem, not a new category."""
        ...

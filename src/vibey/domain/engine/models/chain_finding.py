# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.chain_finding_kind import ChainFindingKind


@dataclass(frozen=True, slots=True)
class ChainFinding:
    """One disagreement, at the seq where it was found."""

    kind: ChainFindingKind
    seq: int
    detail: str

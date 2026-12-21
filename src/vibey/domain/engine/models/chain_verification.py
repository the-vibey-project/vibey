# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.chain_finding import ChainFinding
from vibey.domain.engine.models.chain_link import ChainLink


@dataclass(frozen=True, slots=True)
class ChainVerification:
    """The outcome of one walk: every link, every finding, and the two ends."""

    project_id: UUID
    start: str
    """The link the walk began from: the project's genesis, or `prev_link`."""
    head: str
    """The link after the last event walked; `start` when there were none."""
    links: tuple[ChainLink, ...]
    findings: tuple[ChainFinding, ...]

    @property
    def ok(self) -> bool:
        """Nothing disagreed. Says nothing about events that were not given."""
        return not self.findings

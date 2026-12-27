# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PriorityDecision:
    """What the grant made of one request. `principal` is who asked, as the ledger
    records it -- `operator:NAME`, `source:NAME` or `account:NAME` -- admitted or not."""

    admitted: bool
    principal: str
    reason: str = ""

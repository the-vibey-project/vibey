# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RamTier:
    """One row of the operator's RAM-tier table, held as catalogue data (#383, 8.d)."""

    min_ram_gib: int
    #: Catalogue entry names, in the operator's order.
    candidates: tuple[str, ...]
    evidence: str
    recorded: str

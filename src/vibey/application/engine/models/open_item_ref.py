# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.models.open_item_kind import OpenItemKind


@dataclass(frozen=True, slots=True)
class OpenItemRef:
    """The dedup surface: enough of an already-open item to match a new
    turn's restatement against, without needing the full ledger event."""

    item_id: str
    kind: OpenItemKind
    normalized: str

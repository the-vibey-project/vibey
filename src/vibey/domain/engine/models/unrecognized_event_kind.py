# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UnrecognizedEventKind:
    """A stored event kind this version of vibey has no `EventKind` member for.

    A newer vibey wrote it -- the newer pods of a rolling upgrade, or the release
    a rollback stepped back from -- or an older one did and a later release
    retired the kind. Either way the row is real, append-only history. A reader
    keeps it, so it reaches every full ledger handed on and every range digest;
    what no reader can do is interpret it, so every projection skips it.

    Never names a known kind: construction refuses one, so a known event can
    never hide behind this type and slip past an `is EventKind.X` check.
    """

    value: str
    """The kind exactly as stored -- the same text a newer vibey would read as its
    own member's value, so a hash chain or a JSON record built from `.value`
    comes out identical on both versions."""

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.ledger import Ledger

        if self.value in Ledger._KNOWN_KIND_VALUES:
            raise ValueError(
                f"{self.value!r} is a known event kind; read it as EventKind({self.value!r})"
            )

    def __str__(self) -> str:
        return self.value

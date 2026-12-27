# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue


@dataclass(frozen=True, slots=True)
class UnrecognizedProvenance(UnrecognizedValue):
    """A stored provenance this vibey has no `Provenance` member for (vibey#287).

    A trust class a newer vibey added. An older reader keeps the event and its
    stored text, but it cannot rate a trust class it does not know, so it never
    treats the event as carrying any of the three it does.
    """

    members: ClassVar[frozenset[str]] = frozenset(p.value for p in Provenance)

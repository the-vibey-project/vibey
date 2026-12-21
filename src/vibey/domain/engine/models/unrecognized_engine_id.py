# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue


@dataclass(frozen=True, slots=True)
class UnrecognizedEngineId(UnrecognizedValue):
    """A stored engine id this vibey has no `EngineId` member for (vibey#287).

    The `engine_id` columns are plain text, so a newer vibey adds an engine without
    a migration -- #281's `claudeloop-local` is the first -- and its health rows,
    rotation cursors, ledger events and job requirements reach the older workers of a
    rolling upgrade at once. An older worker can never run such an engine, so it
    never selects one; what it must not do is crash on the row.
    """

    members: ClassVar[frozenset[str]] = frozenset(engine.value for engine in EngineId)

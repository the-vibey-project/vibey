# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping
from enum import StrEnum

from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)


class StoredValueParser[M: StrEnum, U: UnrecognizedValue](StoredValueParserInterface[M, U]):
    """Reads the stored text of one closed vocabulary. Never raises.

    Matching is exact: the column holds a member's value verbatim, so a case variant
    is not that member, it is another value. One class for every vocabulary, so the
    rule cannot drift between them; each vocabulary gets one shared instance beside
    its enum (`ENGINE_ID_PARSER`, `PHASE_PARSER`, ...).
    """

    def __init__(self, members: type[M], unrecognized: Callable[[str], U]) -> None:
        self._members: Mapping[str, M] = {member.value: member for member in members}
        self._unrecognized = unrecognized

    def parse(self, raw: str) -> M | U:
        """The member, or the unrecognized text preserved."""
        member = self._members.get(raw)
        return member if member is not None else self._unrecognized(raw)

    def known(self, raw: str) -> M | None:
        """The member, or None for a value this vibey does not know -- for a
        consumer that can only ever act on a member."""
        return self._members.get(raw)

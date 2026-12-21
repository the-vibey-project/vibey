# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property

from vibey.infrastructure.runners.models.credential_redaction_interface import (
    CredentialRedactionInterface,
)
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes
from vibey.infrastructure.runners.services.interfaces.credential_shape_interface import (
    CredentialShapeInterface,
)
from vibey.infrastructure.runners.services.interfaces.run_cursor_interface import RunCursorInterface
from vibey.infrastructure.runners.services.run_cursor import RunCursor


@dataclass(frozen=True)
class CredentialShape(CredentialShapeInterface):
    """One vendor's credential: a short prefix, then character-class runs.

    The prefix is a fixed number of single-character atoms (see `_PREFIX_ATOM`). Each
    segment then takes the longest run of its class, capped at its maximum, and fails
    below its minimum. That is exactly what the equivalent regex matches when no
    separator character, and no character of the next segment's class, is in a run's
    own class; and redaction stays idempotent when nothing in a shape can match a
    square bracket or match inside the marker. `__post_init__` refuses any shape that
    breaks one of those conditions, so a configured shape cannot silently diverge.
    """

    prefix: str
    segments: tuple[CredentialShapes.Segment, ...]

    def __post_init__(self) -> None:
        self._check_prefix()
        for index, (separator, char_class, minimum, maximum) in enumerate(self.segments):
            if minimum < 0:
                raise ValueError(f"segment {index}: the minimum {minimum} is negative")
            if maximum is not None and maximum < max(minimum, 1):
                raise ValueError(f"segment {index}: the maximum {maximum} is below the minimum")
            if "[" in separator or "]" in separator or re.search(f"[{char_class}]", "[]"):
                raise ValueError(f"segment {index}: a separator or class takes a square bracket")
            if index:
                self._check_boundary(index, separator, char_class)
        if next(self.matches(CredentialShapes.REDACTED, RunCursor), None) is not None:
            raise ValueError(
                f"the shape {self.prefix!r} matches inside the marker {CredentialShapes.REDACTED}"
            )

    def _check_prefix(self) -> None:
        if not re.fullmatch(f"(?:{CredentialShapes._PREFIX_ATOM})+", self.prefix):
            raise ValueError(
                f"the prefix {self.prefix!r} must match a bounded amount of text: plain or "
                "escaped characters and character classes, no quantifier, group or alternation"
            )
        for atom in re.findall(CredentialShapes._PREFIX_ATOM, self.prefix):
            if re.fullmatch(atom, "[") or re.fullmatch(atom, "]"):
                raise ValueError(f"the prefix {self.prefix!r} can match a square bracket")

    def _check_boundary(self, index: int, separator: str, char_class: str) -> None:
        before = self.segments[index - 1][1]
        if separator:
            if re.fullmatch(f"[{before}]", separator[0]):
                raise ValueError(f"segment {index}: the separator is inside the run before it")
            return
        probe = CredentialShapes._characters_either_class_can_match(before, char_class)
        if re.search(f"(?=[{before}])[{char_class}]", probe):
            raise ValueError(f"segments {index - 1} and {index} share a character")

    @cached_property
    def _start(self) -> re.Pattern[str]:
        return re.compile(self.prefix)

    @cached_property
    def _runs(self) -> tuple[re.Pattern[str], ...]:
        return tuple(re.compile(f"[{char_class}]*") for _, char_class, _, _ in self.segments)

    def matches(
        self, text: str, cursor_factory: CredentialRedactionInterface.RunCursorFactory
    ) -> Iterator[tuple[int, int]]:
        cursors = [cursor_factory(text, run) for run in self._runs]
        # Restarting one character on finds a start inside another prefix too, and a
        # literal-led pattern keeps the regex engine's fast literal search.
        candidate = self._start.search(text)
        while candidate is not None:
            stop = self._extent(text, candidate.end(), cursors)
            if stop is not None:
                yield candidate.start(), stop
            candidate = self._start.search(text, candidate.start() + 1)

    def _extent(self, text: str, position: int, cursors: list[RunCursorInterface]) -> int | None:
        for (separator, _, minimum, maximum), cursor in zip(self.segments, cursors, strict=True):
            if not text.startswith(separator, position):
                return None
            position += len(separator)
            available = cursor.end(position) - position
            if available < minimum:
                return None
            position += available if maximum is None else min(available, maximum)
        return position

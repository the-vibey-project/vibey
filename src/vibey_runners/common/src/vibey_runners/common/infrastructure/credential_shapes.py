# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One vendor's credential as data: a short prefix, then character-class runs.

Moved here from vibey's ledger redactor so that the ledger, claudeloop, codexloop and the
repository's secret scan read ONE catalogue of credential shapes (sub-doctrine 10.e).
Pure: no I/O, no clock, no network."""

from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache, cached_property
from typing import cast

from vibey_runners.common.infrastructure.interfaces.credential_redaction_interface import (
    RunCursorFactory,
    RunCursorInterface,
)

REDACTED = "[REDACTED]"

Segment = tuple[str, str, int, int | None]
"""One part of a credential shape: `(separator, character class, minimum, maximum)`. The
separator is literal text that must come first (often empty); the class is a regex
character-class body such as `A-Za-z0-9`; `maximum` is None for an unbounded run."""


class RunCursor:
    """Where a run of one character class ends, remembering only the last run it read.

    Lookups for one segment of one shape never move backwards (each candidate starts
    after the one before it, and every segment's extent grows with its start), so a
    lookup inside the remembered run costs nothing and any other reads only characters
    no earlier lookup read. Each cursor therefore reads each character at most once, in
    constant memory -- unlike an index of every run in the text, which held 70 times the
    text in memory once a single prefix appeared in it.
    """

    def __init__(self, text: str, run: re.Pattern[str]) -> None:
        self._text = text
        self._run = run
        self._low = 0
        self._high = 0
        self._scanned = 0

    @property
    def scanned(self) -> int:
        return self._scanned

    def end(self, index: int) -> int:
        if self._low <= index < self._high:
            return self._high
        # `[class]*` matches at every index, so the match is never None.
        stop = cast(re.Match[str], self._run.match(self._text, index)).end()
        self._scanned += stop - index
        self._low, self._high = index, stop
        return stop


_PREFIX_ATOM = r"\\[sSdDwW]|\\[^A-Za-z0-9]|\[(?:\\.|[^\]\\])+\]|[^\\\[\]()*+?{}|.^$]"
"""One character's worth of prefix: an escaped punctuation mark, a class shorthand, a
character class, or a plain character. No quantifier, group, alternation, anchor or dot."""


@dataclass(frozen=True)
class CredentialShape:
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
    segments: tuple[Segment, ...]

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
        if next(self.matches(REDACTED, RunCursor), None) is not None:
            raise ValueError(f"the shape {self.prefix!r} matches inside the marker {REDACTED}")

    def _check_prefix(self) -> None:
        if not re.fullmatch(f"(?:{_PREFIX_ATOM})+", self.prefix):
            raise ValueError(
                f"the prefix {self.prefix!r} must match a bounded amount of text: plain or "
                "escaped characters and character classes, no quantifier, group or alternation"
            )
        for atom in re.findall(_PREFIX_ATOM, self.prefix):
            if re.fullmatch(atom, "[") or re.fullmatch(atom, "]"):
                raise ValueError(f"the prefix {self.prefix!r} can match a square bracket")

    def _check_boundary(self, index: int, separator: str, char_class: str) -> None:
        before = self.segments[index - 1][1]
        if separator:
            if re.fullmatch(f"[{before}]", separator[0]):
                raise ValueError(f"segment {index}: the separator is inside the run before it")
            return
        probe = _characters_either_class_can_match(before, char_class)
        if re.search(f"(?=[{before}])[{char_class}]", probe):
            raise ValueError(f"segments {index - 1} and {index} share a character")

    @cached_property
    def _start(self) -> re.Pattern[str]:
        return re.compile(self.prefix)

    @cached_property
    def _runs(self) -> tuple[re.Pattern[str], ...]:
        return tuple(re.compile(f"[{char_class}]*") for _, char_class, _, _ in self.segments)

    def matches(self, text: str, cursor_factory: RunCursorFactory) -> Iterator[tuple[int, int]]:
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


_ASCII = "".join(map(chr, range(128)))


def _characters_either_class_can_match(first: str, second: str) -> str:
    """Every character two classes could share, to search for one they both match.

    A class body that is ASCII, has no escape and is not negated can only match ASCII, so
    when either class is one of those, the 128 ASCII characters are enough; otherwise every
    code point is (1.1 million, about 20 ms to build, so only for an unusual shape). A
    module function, beside `_every_character`, because the frozen `CredentialShape`
    checks itself while it is being made and must not carry the large string."""
    for body in (first, second):
        if body.isascii() and "\\" not in body and not body.startswith("^"):
            return _ASCII
    return _every_character()


@cache
def _every_character() -> str:
    """Every code point once, built at the first check that needs it."""
    return "".join(map(chr, range(sys.maxunicode + 1)))

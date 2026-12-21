# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import sys
from functools import cache

from vibey.infrastructure.runners.services.interfaces.credential_shapes_interface import (
    CredentialShapesInterface,
)


class CredentialShapes(CredentialShapesInterface):
    """One vendor's credential as data: a short prefix, then character-class runs.

    Moved here from vibey's ledger redactor so that the ledger, claudeloop, codexloop and the
    repository's secret scan read ONE catalogue of credential shapes (sub-doctrine 10.e).
    Pure: no I/O, no clock, no network."""

    REDACTED = "[REDACTED]"

    Segment = tuple[str, str, int, int | None]

    """One part of a credential shape: `(separator, character class, minimum, maximum)`. The
separator is literal text that must come first (often empty); the class is a regex
character-class body such as `A-Za-z0-9`; `maximum` is None for an unbounded run."""

    _PREFIX_ATOM = r"\\[sSdDwW]|\\[^A-Za-z0-9]|\[(?:\\.|[^\]\\])+\]|[^\\\[\]()*+?{}|.^$]"

    """One character's worth of prefix: an escaped punctuation mark, a class shorthand, a
character class, or a plain character. No quantifier, group, alternation, anchor or dot."""

    _ASCII = "".join(map(chr, range(128)))

    @staticmethod
    def _characters_either_class_can_match(first: str, second: str) -> str:
        """Every character two classes could share, to search for one they both match.

        A class body that is ASCII, has no escape and is not negated can only match ASCII, so
        when either class is one of those, the 128 ASCII characters are enough; otherwise every
        code point is (1.1 million, about 20 ms to build, so only for an unusual shape). A
        module function, beside `_every_character`, because the frozen `CredentialShape`
        checks itself while it is being made and must not carry the large string."""
        for body in (first, second):
            if body.isascii() and "\\" not in body and not body.startswith("^"):
                return CredentialShapes._ASCII
        return CredentialShapes._every_character()

    @staticmethod
    @cache
    def _every_character() -> str:
        """Every code point once, built at the first check that needs it."""
        return "".join(map(chr, range(sys.maxunicode + 1)))

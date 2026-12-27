# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replaces every vendor-shaped credential in free text with one marker.

The family's ONE credential-shape catalogue and matching engine (sub-doctrine 10.e). It began
as vibey's ledger redactor, the richest of the six the family had grown, and absorbed the
shapes the others knew: claudeloop's `sk-ant-` and case-insensitive `Bearer`, codexloop's
`sk-` with hyphens and underscores, and the skills tenant's `github_pat_`. What a runner's
log keeps that free-form ledger text cannot is in `LOOSE_SHAPES`."""

from __future__ import annotations

import heapq
import re
from collections.abc import Iterator, Sequence
from typing import Final

from vibey.infrastructure.runners.models.credential_redaction_interface import (
    CredentialRedactionInterface,
)
from vibey.infrastructure.runners.services.credential_shape import CredentialShape
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes
from vibey.infrastructure.runners.services.interfaces.credential_shape_interface import (
    CredentialShapeInterface,
)
from vibey.infrastructure.runners.services.interfaces.secret_text_redactor_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.services.run_cursor import RunCursor


class SecretTextRedactor(SecretTextRedactorInterface):
    """Replaces every vendor-shaped credential in free text with one `REDACTED` marker.

    A byte is replaced when any shape, matched at any start in the ORIGINAL text, covers
    it; overlapping matches are merged into one span as they stream out, in start order.

    Substituting one regex after another instead let a shorter shape inside a longer
    credential win: in `Bearer sk-AAAAAAAAAAAAAAAA.rest` the `sk-` key was replaced first,
    the Bearer pattern could no longer match across the marker, and "Bearer" and ".rest"
    -- bytes of the token -- survived. Resuming each regex where its last match ended
    missed a credential glued to the one before it (`sk-…sk-…`); restarting it at every
    start was quadratic (31 seconds on `"xoxb-" * 100000`); and indexing every run of a
    class in the text held up to 70 times the text in memory. Now each candidate start
    costs one cursor lookup per segment, each cursor reads each character at most once,
    and the matches are merged without being collected: time is linear in the text
    (each shape's prefix search, plus each segment's cursor) and memory is constant
    beyond the result.

    One search for any prefix at all comes first: most strings -- every log event, every
    streamed word -- hold none, and are returned as they are.

    Merged spans make the result independent of the order of the shapes, and idempotent:
    no shape can match a square bracket or inside the marker (`CredentialShape` checks
    it), so a second pass finds nothing the first did not. Spans that only touch stay
    separate, one marker each.
    """

    _ALNUM = "A-Za-z0-9"

    _BASE64URL = "A-Za-z0-9_-"

    _BEARER = "[Bb][Ee][Aa][Rr][Ee][Rr]"

    DEFAULT_SHAPES: Final[tuple[CredentialShape, ...]] = (
        CredentialShape("sk-", (("", _ALNUM, 16, None),)),  # OpenAI / Anthropic secret keys
        CredentialShape("sk-ant-", (("", _BASE64URL, 20, None),)),  # Anthropic, with its hyphens
        CredentialShape("sk-proj-", (("", _BASE64URL, 16, None),)),  # OpenAI project keys
        CredentialShape("AKIA", (("", "0-9A-Z", 16, 16),)),  # AWS access key id
        CredentialShape("ghp_", (("", _ALNUM, 36, None),)),  # GitHub personal access token
        CredentialShape(
            "gh[ousr]_", (("", _ALNUM, 36, None),)
        ),  # GitHub OAuth, user, server, refresh
        CredentialShape("github_pat_", (("", "A-Za-z0-9_", 22, None),)),  # fine-grained token
        CredentialShape("xox[baprs]-", (("", "A-Za-z0-9-", 10, None),)),  # Slack tokens
        CredentialShape("AIza", (("", _BASE64URL, 35, 35),)),  # Google API key
        CredentialShape(  # JWT
            "eyJ",
            (("", _BASE64URL, 10, None), (".", _BASE64URL, 10, None), (".", _BASE64URL, 10, None)),
        ),
        CredentialShape(_BEARER, (("", r"\s", 1, None), ("", "A-Za-z0-9._~+/=-", 10, None))),
    )
    """Vendor-shaped credentials, independent of the field name they appear under (a
    secret pasted into free text is still a secret). Strict enough for free-form text
    that must survive a no-loss gate: each one names a vendor or a length."""

    LOOSE_SHAPES: Final[tuple[CredentialShape, ...]] = (
        CredentialShape(
            "sk-", (("", _BASE64URL, 16, None),)
        ),  # codexloop's `sk-[A-Za-z0-9_-]{16,}`
        CredentialShape(_BEARER, (("", r"\s", 1, None), ("", "A-Za-z0-9._~+/=-", 1, None))),
    )
    """Shapes the runners' audit logs and event streams keep that free-form ledger text
    cannot: a bare `sk-` run with hyphens also matches ordinary words ("ask-before-running-
    anything"), and a short word after `Bearer`. Over-redacting a log line costs nothing; over-
    redacting a handoff payload breaks the no-loss gate, so the ledger does not use these."""

    ALL_SHAPES: Final[tuple[CredentialShape, ...]] = DEFAULT_SHAPES + LOOSE_SHAPES

    def __init__(
        self,
        shapes: Sequence[CredentialShapeInterface] = DEFAULT_SHAPES,
        cursor_factory: CredentialRedactionInterface.RunCursorFactory = RunCursor,
        marker: str = CredentialShapes.REDACTED,
    ) -> None:
        self._shapes = tuple(shapes)
        self._marker = marker
        self._cursor_factory = cursor_factory
        self._any_prefix = re.compile("|".join(f"(?:{shape.prefix})" for shape in self._shapes))
        for shape in self._shapes:
            if next(shape.matches(marker, RunCursor), None) is not None:
                raise ValueError(f"the marker {marker!r} would be matched by {shape.prefix!r}")

    def redact(self, text: str) -> str:
        if self._any_prefix.search(text) is None:
            return text
        pieces: list[str] = []
        cursor = 0
        for start, stop in self._merged(text):
            pieces += [text[cursor:start], self._marker]
            cursor = stop
        pieces.append(text[cursor:])
        return "".join(pieces)

    def spans(self, text: str) -> list[tuple[int, int]]:
        if self._any_prefix.search(text) is None:
            return []
        return list(self._merged(text))

    def _merged(self, text: str) -> Iterator[tuple[int, int]]:
        streams = [shape.matches(text, self._cursor_factory) for shape in self._shapes]
        current: tuple[int, int] | None = None
        for start, stop in heapq.merge(*streams):
            if current is not None and start < current[1]:
                current = (current[0], max(current[1], stop))
                continue
            if current is not None:
                yield current
            current = (start, stop)
        if current is not None:
            yield current

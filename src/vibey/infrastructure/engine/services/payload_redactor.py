# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one walk that redacts a payload: credentials and people's private details (7.c).

Pure text transform, no I/O. Credential patterns run first, then the private-detail
catalogue, so a token holding `@` or digits is taken whole before the private patterns
could cut it in two. What was replaced is recorded beside it, as a path and a class and
never the value, so the record is inside the payload the appender digests.
"""

from __future__ import annotations

import functools
import math
import re
from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.models.payload_redaction_class import PayloadRedactionClass
from vibey.domain.engine.services.interfaces.private_detail_patterns_interface import (
    PrivateDetailPatternsInterface,
)
from vibey.domain.engine.services.private_details import PrivateDetails
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.services.interfaces.payload_redactor_interface import (
    PayloadRedactorInterface,
)
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes
from vibey.infrastructure.runners.services.interfaces.secret_text_redactor_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor


class PayloadRedactor(PayloadRedactorInterface):
    """Redacts sensitive keys, credential shapes and private details, at any depth."""

    _SENSITIVE_KEY_NAMES: Final = re.compile(
        r"(api[_-]?key|secret|password|passwd|token|auth[_-]?header|private[_-]?key|access[_-]?key)",
        re.IGNORECASE,
    )

    #: The names token figures travel under: a turn's counts (`TurnCompleted`) and a
    #: measurement's readings, which are floats. Each contains "token" and none is a
    #: credential: a finite number under exactly one of these names is kept, anything
    #: else under them is redacted as before.
    _COUNT_KEY_NAMES: Final[frozenset[str]] = frozenset(
        {"input_tokens", "output_tokens", "tokens_per_second"}
    )

    _TEXT_REDACTOR: Final[SecretTextRedactorInterface] = SecretTextRedactor()

    def __init__(self, *, private_details: PrivateDetailPatternsInterface | None = None) -> None:
        self._private = (
            private_details if private_details is not None else PrivateDetails.private_details()
        )

    def redact(self, payload: Mapping[str, object]) -> dict[str, object]:
        notes: dict[tuple[str, str], None] = {}  # an ordered set of (path, class)
        prior = payload.get(PublicationPolicy.REDACTIONS_FIELD)
        if PublicationPolicy.REDACTIONS_FIELD in payload:
            self._take_prior(prior, notes)
        redacted = {
            key: self._value(key, value, self._child("", key), notes)
            for key, value in payload.items()
            if key != PublicationPolicy.REDACTIONS_FIELD
        }
        if notes:
            redacted[PublicationPolicy.REDACTIONS_FIELD] = [
                {"path": path, "class": kind} for path, kind in notes
            ]
        return redacted

    def _take_prior(self, prior: object, notes: dict[tuple[str, str], None]) -> None:
        """An earlier record, kept first. Anything that is not one is dropped and recorded,
        so a caller cannot smuggle a value past the walk in the record's own field."""
        entries: list[tuple[str, str]] = []
        for item in prior if isinstance(prior, list) else [None]:
            if isinstance(item, Mapping) and set(item) == {"path", "class"}:
                path, kind = item["path"], item["class"]
                if isinstance(path, str) and kind in tuple(PayloadRedactionClass):
                    entries.append((self._scrub_path(path), str(kind)))
                    continue
            entries = [
                (
                    self._child("", PublicationPolicy.REDACTIONS_FIELD),
                    PayloadRedactionClass.CREDENTIAL_KEY.value,
                )
            ]
            break
        notes.update(dict.fromkeys(entries))

    def _value(
        self, key: str | None, value: object, path: str, notes: dict[tuple[str, str], None]
    ) -> object:
        if key in self._COUNT_KEY_NAMES and self._is_figure(value):
            return value
        # A sensitive or private key takes the whole value, whatever its type.
        if key is not None:
            if self._SENSITIVE_KEY_NAMES.search(key):
                return self._whole(value, path, PayloadRedactionClass.CREDENTIAL_KEY, notes)
            if self._private.is_private_key(key):
                return self._whole(value, path, PayloadRedactionClass.PRIVATE_DETAIL_KEY, notes)
        if isinstance(value, str):
            text = self._TEXT_REDACTOR.redact(value)
            if text != value:
                notes[(path, PayloadRedactionClass.CREDENTIAL_VALUE.value)] = None
            text, classes = self._private.replace(text, CredentialShapes.REDACTED)
            notes.update(dict.fromkeys((path, kind.value) for kind in classes))
            return text
        if isinstance(value, Mapping):
            return {
                name: self._value(name, item, self._child(path, name), notes)
                for name, item in value.items()
            }
        if isinstance(value, list | tuple):
            return [
                self._value(None, item, f"{path}/{index}", notes)
                for index, item in enumerate(value)
            ]
        return value

    @staticmethod
    def _is_figure(value: object) -> bool:
        return type(value) is int or (type(value) is float and math.isfinite(value))

    @staticmethod
    def _whole(
        value: object,
        path: str,
        kind: PayloadRedactionClass,
        notes: dict[tuple[str, str], None],
    ) -> str:
        # A value that already is the marker was redacted before; nothing is redacted now.
        if value != CredentialShapes.REDACTED:
            notes[(path, kind.value)] = None
        return CredentialShapes.REDACTED

    def _child(self, path: str, key: object) -> str:
        """The RFC 6901 pointer of `key` under `path`. A key that is itself a secret or a
        private detail never reaches the record."""
        name = str(key)
        if self._is_secret_text(name):
            name = CredentialShapes.REDACTED
        return f"{path}/" + name.replace("~", "~0").replace("/", "~1")

    def _scrub_path(self, path: str) -> str:
        return "/".join(
            CredentialShapes.REDACTED
            if self._is_secret_text(part.replace("~1", "/").replace("~0", "~"))
            else part
            for part in path.split("/")
        )

    def _is_secret_text(self, text: str) -> bool:
        return self._TEXT_REDACTOR.redact(text) != text or bool(self._private.find(text))

    @classmethod
    @functools.cache
    def payload_redactor(cls) -> PayloadRedactor:
        """The default redactor; stateless, so one instance serves every caller."""
        return cls()

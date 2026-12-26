# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one walk that redacts a payload: credentials and people's private details (7.c).

Pure text transform, no I/O. Credential patterns run first, then the private-detail
catalogue, so a token holding `@` or digits is taken whole before the private patterns
could cut it in two.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.services.interfaces.private_detail_patterns_interface import (
    PrivateDetailPatternsInterface,
)
from vibey.domain.engine.services.private_details import PrivateDetails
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

    #: The two names a turn's token counts travel under (`TurnCompleted`). Each
    #: contains "token", and each is a count: a whole number under exactly one of
    #: these names is kept, anything else under them is redacted as before.
    _COUNT_KEY_NAMES: Final[frozenset[str]] = frozenset({"input_tokens", "output_tokens"})

    _TEXT_REDACTOR: Final[SecretTextRedactorInterface] = SecretTextRedactor()

    def __init__(self, *, private_details: PrivateDetailPatternsInterface | None = None) -> None:
        self._private = (
            private_details if private_details is not None else PrivateDetails.private_details()
        )

    def redact(self, payload: Mapping[str, object]) -> dict[str, object]:
        return {key: self._value(key, value) for key, value in payload.items()}

    def _value(self, key: str | None, value: object) -> object:
        if key in self._COUNT_KEY_NAMES and type(value) is int:
            return value
        # A sensitive or private key takes the whole value, whatever its type.
        if key is not None and (
            self._SENSITIVE_KEY_NAMES.search(key) or self._private.is_private_key(key)
        ):
            return CredentialShapes.REDACTED
        if isinstance(value, str):
            text = self._TEXT_REDACTOR.redact(value)
            return self._private.replace(text, CredentialShapes.REDACTED)[0]
        if isinstance(value, Mapping):
            return self.redact(value)
        if isinstance(value, list | tuple):
            return [self._value(None, item) for item in value]
        return value

    @classmethod
    @functools.cache
    def payload_redactor(cls) -> PayloadRedactor:
        """The default redactor; stateless, so one instance serves every caller."""
        return cls()

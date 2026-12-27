# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import unquote

from vibey.infrastructure.engine.services.interfaces.otlp_header_parser_interface import (
    OtlpHeaderParserInterface,
)

if TYPE_CHECKING:
    pass
from vibey.infrastructure.engine.models.otlp_unavailable_error import OtlpUnavailableError


class OtlpHeaderParser(OtlpHeaderParserInterface):
    def parse(self, raw: str | None, *, source: str) -> dict[str, str]:
        headers: dict[str, str] = {}
        for pair in (raw or "").split(","):
            if not pair.strip():
                continue
            name, separator, value = pair.partition("=")
            if not separator or not name.strip():
                # Name the variable, never its contents: the value is a credential.
                raise OtlpUnavailableError(
                    f"{source} is not a comma-separated list of name=value headers"
                )
            headers[name.strip()] = unquote(value.strip())
        return headers

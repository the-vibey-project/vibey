# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dump's bytes, refused if they declare a DTD or entity or are not UTF-8."""

from __future__ import annotations

from typing import IO, Final

from vibey.infrastructure.engine.services.interfaces.refusing_xml_stream_interface import (
    RefusingXmlStreamInterface,
)


class RefusingXmlStream(RefusingXmlStreamInterface):
    """Declared by `RefusingXmlStreamInterface`. Page text is XML-escaped in an export, so a
    literal declaration is only ever a real one."""

    _FORBIDDEN: Final = (b"<!DOCTYPE", b"<!ENTITY", b"\x00")

    def __init__(self, raw: IO[bytes]) -> None:
        self._raw = raw
        self._tail = b""

    def read(self, size: int = -1) -> bytes:
        chunk = self._raw.read(size)
        seen = self._tail + chunk
        if any(forbidden in seen for forbidden in self._FORBIDDEN):
            raise ValueError("dump declares a DTD or entity, or is not UTF-8: refused")
        self._tail = seen[-16:]
        return chunk

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fakes for the ledger tier ports."""

from vibey.infrastructure.engine.services.interfaces.compression_codec_interface import (
    CompressionCodecInterface,
)
from vibey.infrastructure.engine.services.zlib_codec import ZlibCodec


class LossyCodec(CompressionCodecInterface):
    """Compresses faithfully and reads back with one stretch of bytes changed.

    The defect a verification step exists to catch: the stored copy still opens, still
    parses and still names the right record, but it is not what went in.
    """

    def __init__(self, was: bytes, becomes: bytes) -> None:
        self._was = was
        self._becomes = becomes

    def compress(self, data: bytes) -> bytes:
        return ZlibCodec.default_codec().compress(data)

    def decompress(self, data: bytes) -> bytes:
        return ZlibCodec.default_codec().decompress(data).replace(self._was, self._becomes)

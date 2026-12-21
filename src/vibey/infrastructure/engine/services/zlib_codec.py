# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Lossless compression for ledger records (vibey#114).

Tiers move from raw (JSON) to compressed (zstd/lz4).
The core requirement is bit-for-bit reconstruction.
"""

from __future__ import annotations

import functools
import zlib

from vibey.infrastructure.engine.services.interfaces.compression_codec_interface import (
    CompressionCodecInterface,
)
from vibey.infrastructure.engine.services.interfaces.zlib_codec_interface import ZlibCodecInterface


class ZlibCodec(ZlibCodecInterface, CompressionCodecInterface):
    """The standard-library lossless codec used by compressed ledger tiers."""

    def compress(self, data: bytes) -> bytes:
        return zlib.compress(data, level=9)

    def decompress(self, data: bytes) -> bytes:
        return zlib.decompress(data)

    @classmethod
    @functools.cache
    def default_codec(cls) -> ZlibCodec:
        return ZlibCodec()

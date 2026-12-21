# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.compression_codec_interface import (
    CompressionCodecInterface,
)


@runtime_checkable
class ZlibCodecInterface(CompressionCodecInterface, Protocol):
    """The zlib implementation of the lossless compression port."""

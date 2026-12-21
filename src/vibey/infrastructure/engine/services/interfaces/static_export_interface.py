# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StaticExport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.html_safe_json_interface import (
        HtmlSafeJsonInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.shard_header_codec_interface import (
        ShardHeaderCodecInterface,
    )


@runtime_checkable
class StaticExportInterface(Protocol):
    @classmethod
    def shard_headers(cls) -> ShardHeaderCodecInterface: ...

    @classmethod
    def html_safe_json(cls) -> HtmlSafeJsonInterface: ...

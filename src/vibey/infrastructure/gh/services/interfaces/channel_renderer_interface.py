# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class ChannelRendererInterface(Protocol):
    def digests(self, artifacts: Path) -> dict[str, str]: ...

    def render_text(
        self,
        text: str,
        *,
        registry: Any,
        channel: Any,
        version: str,
        digests: Mapping[str, str],
        source: str = ...,
    ) -> str: ...

    def render_channel(
        self, registry: Any, channel: Any, *, version: str, artifacts: Path, root: Path, out: Path
    ) -> tuple[Path, ...]: ...

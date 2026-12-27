# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A lane answers with whatever the operation returned; a port promises `bytes`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.engine.services.interfaces.surface_bytes_answer_interface import (
    SurfaceBytesAnswerInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


class SurfaceBytesAnswer(SurfaceBytesAnswerInterface):
    def of(self, surface: SurfaceName, operation: str, result: object) -> bytes:
        if isinstance(result, bytes):
            return result
        raise RuntimeError(
            f"{surface.value}.{operation} answered {type(result).__name__}, not bytes"
        )

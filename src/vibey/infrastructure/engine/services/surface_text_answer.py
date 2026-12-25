# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A lane answers with whatever the operation returned; a port promises a `str`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.engine.services.interfaces.surface_text_answer_interface import (
    SurfaceTextAnswerInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


class SurfaceTextAnswer(SurfaceTextAnswerInterface):
    def of(self, surface: SurfaceName, operation: str, result: object) -> str:
        if isinstance(result, str):
            return result
        raise RuntimeError(f"{surface.value}.{operation} answered {type(result).__name__}, not str")

    def optional(self, surface: SurfaceName, operation: str, result: object) -> str | None:
        if result is None or isinstance(result, str):
            return result
        raise RuntimeError(
            f"{surface.value}.{operation} answered {type(result).__name__}, not str | None"
        )

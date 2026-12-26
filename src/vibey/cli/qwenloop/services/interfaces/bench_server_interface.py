# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An endpoint a bench can attach to: interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.model_profile import ModelProfile


@runtime_checkable
class BenchServerInterface(InferenceServerInterface, Protocol):
    """An endpoint a bench can attach to."""

    @property
    def profile(self) -> ModelProfile: ...

    async def check(self) -> object:
        """Raise `RuntimeError` naming what is wrong with the endpoint."""
        ...

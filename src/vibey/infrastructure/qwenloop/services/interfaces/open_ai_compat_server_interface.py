# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)


@runtime_checkable
class OpenAiCompatServerInterface(InferenceServerInterface, Protocol):
    @property
    def profile(self) -> object: ...

    async def check(self) -> None: ...

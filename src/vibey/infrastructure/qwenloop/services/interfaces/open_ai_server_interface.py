# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Contracts for qwenloop's OpenAI-compatible server adapters."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)


@runtime_checkable
class OpenAiServerInterface(InferenceServerInterface, Protocol):
    @property
    def binary(self) -> str: ...

    @property
    def backend(self) -> object: ...

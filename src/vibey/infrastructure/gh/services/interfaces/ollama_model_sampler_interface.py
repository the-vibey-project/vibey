# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.model_sampler_interface import (
    ModelSamplerInterface,
)


@runtime_checkable
class OllamaModelSamplerInterface(ModelSamplerInterface, Protocol):
    """The Ollama model sampler."""

    @staticmethod
    def resolve_base_url(
        explicit: str | None = ..., *, environ: Mapping[str, str] | None = ..., fallback: str = ...
    ) -> str: ...

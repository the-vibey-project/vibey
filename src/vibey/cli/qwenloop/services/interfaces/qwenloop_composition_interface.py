# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QwenloopComposition` offers: each collaborator it holds; interfaces declare, they never consume."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.qwenloop.services.interfaces.ollama_model_probe_interface import (
        OllamaModelProbeInterface,
    )
    from vibey.application.qwenloop.services.interfaces.ollama_probe_interface import (
        OllamaProbeInterface,
    )


@runtime_checkable
class QwenloopCompositionInterface(Protocol):
    @property
    def total_memory(self) -> Callable[[], int | None]: ...

    @property
    def which(self) -> Callable[[str], str | None]: ...

    @property
    def system(self) -> Callable[[], str]: ...

    @property
    def run(self) -> Callable[..., subprocess.CompletedProcess[str]]: ...

    @property
    def kill(self) -> Callable[[int, int], None]: ...

    @property
    def time_ns(self) -> Callable[[], int]: ...

    @property
    def cache_path(self) -> Callable[[str], Path]: ...

    @property
    def identity(self) -> object: ...

    @property
    def llama_server(self) -> Callable[[], Any]: ...

    @property
    def vllm_server(self) -> Callable[[], Any]: ...

    @property
    def compat_server(self) -> Callable[..., Any]: ...

    @property
    def runner_factory(self) -> Callable[..., Any]: ...

    @property
    def ollama_probe(self) -> OllamaProbeInterface: ...

    @property
    def model_probe(self) -> OllamaModelProbeInterface: ...

    @property
    def github(self) -> object: ...

    @property
    def gateway(self) -> type[Any]: ...

    @property
    def turn_worker(self) -> Callable[..., Any]: ...

    @property
    def benchmark(self) -> type[Any]: ...

    @property
    def model_cache(self) -> Callable[[], Any]: ...

    @property
    def clock(self) -> Callable[[], Any]: ...

    @property
    def schema_chat(self) -> Callable[[], Any]: ...

    @classmethod
    def bind(cls, ctx: Any) -> None:
        """Make the composition on `ctx.obj`, if any, the current one until the command ends."""
        ...

    @classmethod
    def current(cls) -> QwenloopCompositionInterface:
        """The bound composition, else production."""
        ...

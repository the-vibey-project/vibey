# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for choosing which inference backend a run uses."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.backend import Backend
    from vibey.domain.qwenloop.models.backend_choice import BackendChoice
    from vibey.domain.qwenloop.models.hardware import Hardware


@runtime_checkable
class BackendSelectorInterface(Protocol):
    """Deterministic: the same request, hardware, and configuration give the same backend."""

    def select(
        self,
        requested: Backend,
        hardware: Hardware,
        *,
        vllm_installed: bool,
        endpoint_configured: bool,
        ollama_available: bool = ...,
    ) -> BackendChoice:
        """An explicit request wins, then a configured endpoint, then a running local
        Ollama, then the hardware."""
        ...

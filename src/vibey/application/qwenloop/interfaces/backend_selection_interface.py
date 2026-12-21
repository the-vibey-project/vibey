# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for choosing which inference backend a run uses."""

from typing import Protocol, runtime_checkable

from vibey.domain.qwenloop.model import Backend, BackendChoice, Hardware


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
        ollama_available: bool = False,
    ) -> BackendChoice:
        """An explicit request wins, then a configured endpoint, then a running local
        Ollama, then the hardware."""
        ...

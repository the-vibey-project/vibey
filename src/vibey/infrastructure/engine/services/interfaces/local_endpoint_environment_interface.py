# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for resolving the local engines and their one endpoint.

Mirrors `vibey/infrastructure/engines/local_engines.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class LocalEndpointEnvironmentInterface(Protocol):
    """Renders the operator's one local endpoint setting into one engine's own env."""

    def overlay_for(self, engine_id: EngineId) -> dict[str, str]:
        """The variables to layer over `engine_id`'s process environment; empty when the
        engine needs none or the operator already set them."""
        ...

    def model_for(self, engine_id: EngineId) -> str | None:
        """The model `engine_id` runs when it reaches the engine by a path vibey knows:
        a local runner's own model variable (`GPTOSSLOOP_MODEL`, `QWENLOOP_MODEL`), else
        the one `overlay_for` hands it (gptossloop only, only while `VIBEY_OLLAMA_URL` is
        set); None otherwise. Raises ConfigError for a malformed
        endpoint setting whenever `overlay_for` would, whatever else is set."""
        ...

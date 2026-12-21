# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for building a descriptor from the operator's configuration.

Mirrors `vibey/infrastructure/engines/descriptors.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.claudeloop_local_config import ClaudeloopLocalConfig
    from vibey.domain.engine.services.engine_descriptor import EngineDescriptor


@runtime_checkable
class ClaudeloopLocalDescriptorsInterface(Protocol):
    """Builds the claudeloop-local descriptor for one configured backend profile."""

    def build(self, config: ClaudeloopLocalConfig | None = ...) -> EngineDescriptor:
        """The descriptor for `config`, or for the defaults (profile `local`) when None."""
        ...

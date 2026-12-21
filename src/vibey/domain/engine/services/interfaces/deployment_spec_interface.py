# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeploymentSpec` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DeploymentSpecInterface(Protocol):
    def scope_digest(self) -> str:
        """Returns deterministic SHA256 hex digest of the target deployment scope."""
        ...

    def validate(self) -> list[str]:
        """Validates that all mandatory fields are present and safe."""
        ...

    def is_valid(self) -> bool: ...

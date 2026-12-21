# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `UnsupportedTopology` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.deployment_spec_interface import (
        DeploymentSpecInterface,
    )


@runtime_checkable
class UnsupportedTopologyInterface(Protocol):
    @staticmethod
    def render_template(spec: DeploymentSpecInterface, *, image: str = ...) -> dict[str, Any]: ...

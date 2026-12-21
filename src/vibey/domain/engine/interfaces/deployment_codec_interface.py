# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the deployment spec codec.

Mirrors `vibey/domain/deployment_codec.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.deployment import DeploymentSpec


@runtime_checkable
class DeploymentSpecCodecInterface(Protocol):
    """A deployment spec as a JSON-safe payload and back, with a content digest."""

    def to_payload(self, spec: DeploymentSpec) -> dict[str, object]:
        """The spec as JSON types only: tuples as lists, the tags as a dict."""
        ...

    def from_payload(self, payload: Mapping[str, object]) -> DeploymentSpec:
        """The inverse. Raises `InvalidDeploymentPayload` naming the path at fault."""
        ...

    def digest(self, spec: DeploymentSpec) -> str:
        """The ledger's canonical hash of the payload."""
        ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
)


@runtime_checkable
class GitLabTransportInterface(ForgeTransportInterface, Protocol):
    """The GitLab transport implementation."""

    timeout: float

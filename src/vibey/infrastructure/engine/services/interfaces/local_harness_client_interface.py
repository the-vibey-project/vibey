# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `LocalHarnessClient` offers: the requester port. Interfaces declare; they never
consume."""

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.harness_client_interface import (
    HarnessClientInterface,
)


@runtime_checkable
class LocalHarnessClientInterface(HarnessClientInterface, Protocol):
    """The requester port, over a detached instance on this machine."""

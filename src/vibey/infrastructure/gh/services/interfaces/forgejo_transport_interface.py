# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
)


@runtime_checkable
class ForgejoTransportInterface(ForgeTransportInterface, Protocol):
    """The Forgejo transport implementation.

    `timeout` is declared here rather than on `ForgeTransportInterface` because only the two
    HTTP transports have one: the `gh` transport shells out to a client that owns its own.
    Left undeclared, the seam this change exists to add would be invisible to any caller
    typed against this interface -- a public attribute that works and cannot be seen is not
    a seam (ADR-0016: interfaces declare).
    """

    timeout: float

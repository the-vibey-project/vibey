# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The named contract of the local stack's composition (#681, ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)


@runtime_checkable
class LocalStackCompositionInterface(LocalStackFactoryInterface, Protocol):
    """The `LocalStackFactory` port as this host's adapters serve it."""

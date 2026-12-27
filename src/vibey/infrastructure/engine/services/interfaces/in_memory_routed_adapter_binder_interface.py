# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory routed adapter binder seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface,
)


@runtime_checkable
class InMemoryRoutedAdapterBinderInterface(RoutedAdapterBinderInterface, Protocol):
    """The in-memory implementation of the routed adapter binder port."""

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface as RoutedAdapterBinderPort,
)


@runtime_checkable
class RoutedAdapterBinderInterface(RoutedAdapterBinderPort, Protocol):
    """The application's binder seam, as the loop-service binder offers it."""

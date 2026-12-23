# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The executor that calls the surface's adapter."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)


@runtime_checkable
class SurfaceOperationHandlerInterface(SurfaceExecutorInterface, Protocol):
    """The core of a surface lane. Others wrap or replace it behind `SurfaceExecutorInterface`."""

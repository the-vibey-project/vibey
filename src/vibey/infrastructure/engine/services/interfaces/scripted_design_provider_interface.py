# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.design_provider_interface import (
    DesignProviderInterface,
)


@runtime_checkable
class ScriptedDesignProviderInterface(DesignProviderInterface, Protocol):
    """The deterministic provider used by demos and tests."""

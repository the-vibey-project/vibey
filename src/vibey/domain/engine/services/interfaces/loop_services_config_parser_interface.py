# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads `[loop_services]` from an already-parsed `vibey.toml`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
        LoopServicesConfigInterface,
    )


@runtime_checkable
class LoopServicesConfigParserInterface(Protocol):
    def parse(self, data: Mapping[str, Any]) -> LoopServicesConfigInterface: ...

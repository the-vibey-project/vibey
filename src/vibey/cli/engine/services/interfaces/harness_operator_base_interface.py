# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract the harness's operator commands share. Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
        HarnessCompositionInterface,
    )


@runtime_checkable
class HarnessOperatorBaseInterface(Protocol):
    def open(self, config: Path | None, environ: Mapping[str, str]) -> HarnessCompositionInterface:
        """The harness for this configuration."""
        ...

    def refuse(self, verb: str, reason: object) -> int:
        """Say why the command cannot run, and answer 2."""
        ...

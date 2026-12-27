# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `ForgeCommand` (vibey ADR-0016)."""

from __future__ import annotations

import argparse
from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)


@runtime_checkable
class ForgeCommandInterface(Protocol):
    """Runs one `vibey-gh forge` verb against one forge."""

    def run(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        """Run the parsed verb; the exit status."""
        ...

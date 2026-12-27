# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for `vibey acp`: the stdio Agent Client Protocol command (SP-ACP)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AcpCommandInterface(Protocol):
    def run(self, *, no_bootstrap: bool) -> None:
        """Guard stdout, read `[acp]`, and serve ACP over stdio until stdin closes.
        `no_bootstrap` turns `[acp] auto_bootstrap` off for this process."""
        ...

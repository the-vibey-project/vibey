# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CommandSecurityPolicy` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class CommandSecurityPolicyInterface(Protocol):
    def is_allowed(self, command: Sequence[str] | str) -> bool: ...

    def check_command(self, command: Sequence[str] | str) -> None: ...

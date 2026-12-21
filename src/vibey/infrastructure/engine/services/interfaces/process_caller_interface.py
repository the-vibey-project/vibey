# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.caller_identity_interface import (
    CallerIdentityInterface,
)


@runtime_checkable
class ProcessCallerInterface(CallerIdentityInterface, Protocol):
    """The account this process runs as: uid from the OS, name from pwd."""

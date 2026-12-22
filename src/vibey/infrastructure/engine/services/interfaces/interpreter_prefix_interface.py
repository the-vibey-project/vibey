# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The running interpreter's prefixes; they differ inside a venv."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class InterpreterPrefixInterface(Protocol):
    def prefix(self) -> str: ...

    def base_prefix(self) -> str: ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import sys

from vibey.infrastructure.engine.services.interfaces.interpreter_prefix_interface import (
    InterpreterPrefixInterface,
)


class InterpreterPrefix(InterpreterPrefixInterface):
    """The running interpreter's prefixes; they differ inside a venv."""

    def prefix(self) -> str:
        return sys.prefix

    def base_prefix(self) -> str:
        return sys.base_prefix

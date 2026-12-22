# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import shutil

from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)


class ExecutableLocator(ExecutableLocatorInterface):
    """Where a program is on this machine."""

    def which(self, name: str) -> str | None:
        return shutil.which(name)

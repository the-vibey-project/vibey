# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HarnessRoutingEnvironment` offers."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessRoutingEnvironmentInterface(Protocol):
    def overlay(self) -> dict[str, str]: ...

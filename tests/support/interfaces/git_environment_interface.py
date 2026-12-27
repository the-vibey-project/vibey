# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InheritedGitEnvironment` offers; interfaces declare, they never consume."""

from typing import Protocol


class InheritedGitEnvironmentInterface(Protocol):
    def remove(self) -> tuple[str, ...]:
        """Remove every inherited git variable; return the removed names, sorted."""
        ...

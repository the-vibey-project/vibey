# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a site's robots.txt says to one agent."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class RobotsRulesInterface(Protocol):
    def allowed(self, path: str) -> bool:
        """True when `path`, with its query, may be requested."""
        ...

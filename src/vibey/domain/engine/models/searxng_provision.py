# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearxngProvision:
    """What `provision.json` holds: the SearXNG vibey installed. A value type."""

    image: str
    port: int
    marker: str
    label: str
    runtime: str

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SiemConfig:
    """`[siem]`: the SIEM surface (sovereign default: Wazuh indexer)."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    index: str = "vibey-audit"

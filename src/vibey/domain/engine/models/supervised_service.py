# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Literal

type RestartPolicy = Literal["on-failure", "always"]


@dataclass(frozen=True)
class SupervisedService:
    """One process the service manager keeps running."""

    name: str
    label: str
    argv: tuple[str, ...]
    working_directory: str
    log_path: str
    restart: RestartPolicy = "on-failure"

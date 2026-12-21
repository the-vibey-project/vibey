# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True, frozen=True)
class VmSpec:
    """One instance to create: its name, the single directory it may write, and its label."""

    name: str
    run_id: str
    worktree: Path
    proxy_host: str
    proxy_port: int

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True)
class SupervisorPaths:
    """The resolved places a plan is built from: every one absolute, none defaulted."""

    vibey: str
    python: str
    repo: str
    env_file: str
    log_dir: str
    state_env_file: str = ""

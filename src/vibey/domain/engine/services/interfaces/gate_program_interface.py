# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one question a gate that never started raises: whose is it to fix?"""

from typing import Protocol


class GateProgramInterface(Protocol):
    @staticmethod
    def is_inside(program: str, directory: str) -> bool:
        """Whether `program` is a path naming something inside `directory`. A bare name
        is looked up on PATH, so it is never inside."""
        ...

    @staticmethod
    def made_by_the_work(program: str, checkout: str, cwd: str | None = None) -> bool:
        """Whether the work in `checkout` was to provide `program`, run from `cwd`, so its
        absence is the work's fault and worth a repair."""
        ...

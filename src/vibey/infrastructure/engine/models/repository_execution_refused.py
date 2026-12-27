# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.domain.engine.models.vibey_error import VibeyError


class RepositoryExecutionRefused(VibeyError):
    """The repository's own config names a program vibey's git would have run."""

    def __init__(self, directory: Path, keys: tuple[str, ...], *, reason: str = "") -> None:
        self.directory = directory
        self.keys = keys
        what = reason or f"its own config declares {', '.join(keys)}, a program git would run here"
        super().__init__(
            f"refusing to run git in {directory}: {what}. A repository's config may not "
            "name a filter or merge driver for vibey's own git calls; declare one you "
            "need in your global git config instead (SECURITY.md §5)."
        )

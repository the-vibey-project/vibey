# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RepoState:
    branch: str
    head_sha: str
    worktree_path: str
    dirty_paths: tuple[str, ...]
    last_savepoint: str | None
    integration_branch: str | None

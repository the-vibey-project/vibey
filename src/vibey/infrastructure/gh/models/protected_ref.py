# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProtectedRef:
    """A branch the forge refuses to let anyone rewrite: a GitHub ruleset or branch
    protection, a GitLab or Forgejo protected branch. `ref` is the branch name."""

    ref: str

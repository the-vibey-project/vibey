# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class ForgeKind(StrEnum):
    """Every forge the standard names. Naming one is not the same as having an adapter for
    it: which kinds `[platform] kind` accepts today is configuration's to say."""

    GITHUB = "github"
    GITLAB = "gitlab"
    FORGEJO = "forgejo"
    BITBUCKET = "bitbucket"

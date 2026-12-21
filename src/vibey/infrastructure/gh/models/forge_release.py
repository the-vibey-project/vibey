# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ForgeRelease:
    """A published or draft release. `tag` is the tag it is cut from, `name` its title.

    A forge may return a release without a tag (GitHub's untagged drafts), so either may be
    empty and `label` is the one a person would recognise.
    """

    tag: str
    name: str = ""
    draft: bool = False

    @property
    def label(self) -> str:
        return self.tag or self.name

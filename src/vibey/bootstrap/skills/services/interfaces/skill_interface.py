# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Skill` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SkillInterface(Protocol):
    @property
    def directory(self) -> Path:
        """The skill directory — what gets copied into ``~/.claude/skills``."""
        ...

    @staticmethod
    def marketplace_root() -> Path:
        """Return the marketplace folder: ``.claude-plugin/marketplace.json`` beside ``plugins/``."""
        ...

    @staticmethod
    def plugins_root() -> Path:
        """Return the directory holding the plugin tree, inside :func:`marketplace_root`."""
        ...

    @staticmethod
    def marketplace_manifest_path() -> Path:
        """Return the path to ``marketplace.json`` for ``/plugin marketplace add``."""
        ...

    @staticmethod
    def marketplace_manifest() -> dict[str, Any]:
        """Return the parsed marketplace manifest."""
        ...

    @staticmethod
    def iter_skills(plugin: str | None = ...) -> Iterator[SkillInterface]:
        """Yield every :class:`Skill`, sorted by plugin then skill name."""
        ...

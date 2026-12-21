# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SabbathLocation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SabbathLocationInterface(Protocol):
    @staticmethod
    def host_zone(environ: Mapping[str, str] | None = ..., localtime: Path | None = ...) -> str:
        """The host's IANA zone name: `$TZ`, else the target of `/etc/localtime`, else ''."""
        ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.channel_interface import ChannelInterface


@runtime_checkable
class ChannelRegistryInterface(Protocol):
    source: Path

    repository: str

    governance_url: str

    governance_path: str

    release_tag: str

    release_url: str

    committer_name: str

    committer_email: str

    channels: tuple[ChannelInterface, ...]

    def enabled_for(self, branch: str) -> tuple[ChannelInterface, ...]: ...

    def named(self, name: str) -> ChannelInterface: ...

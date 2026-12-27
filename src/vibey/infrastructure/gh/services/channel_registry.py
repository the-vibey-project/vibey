# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.channel_error import ChannelError
from vibey.infrastructure.gh.services.channel import Channel
from vibey.infrastructure.gh.services.interfaces.channel_registry_interface import (
    ChannelRegistryInterface,
)


@dataclass(frozen=True)
class ChannelRegistry(ChannelRegistryInterface):
    source: Path
    repository: str
    governance_url: str
    governance_path: str
    release_tag: str
    release_url: str
    committer_name: str
    committer_email: str
    channels: tuple[Channel, ...]

    def enabled_for(self, branch: str) -> tuple[Channel, ...]:
        return tuple(c for c in self.channels if c.enabled and branch in c.branches)

    def named(self, name: str) -> Channel:
        for channel in self.channels:
            if channel.name == name:
                return channel
        raise ChannelError(f"no channel named {name!r} in {self.source}")

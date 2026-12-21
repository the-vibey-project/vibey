# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.probe import Probe
from vibey.infrastructure.gh.services.interfaces.channel_interface import ChannelInterface


@dataclass(frozen=True)
class Channel(ChannelInterface):
    name: str
    ecosystem: str
    publisher: str
    branches: tuple[str, ...]
    definition: tuple[str, ...]
    excludes: str
    enabled: bool
    credential: str = ""
    grace_hours: int = 24
    runner: str = "ubuntu-latest"
    probe: Probe | None = None
    probe_reason: str = ""
    files: tuple[tuple[str, str], ...] = ()
    workflow: str = ""
    job: str = ""
    remote: str = ""
    push_branch: str = "main"
    commit_message: str = "vibey {version}"
    upstream: str = ""
    base: str = ""
    branch_name: str = "{channel}-{version}"
    pr_title: str = ""
    pr_body: str = ""
    assets: tuple[str, ...] = ()
    commands: tuple[tuple[str, ...], ...] = ()
    options: tuple[tuple[str, str], ...] = ()

    def option(self, key: str, default: str = "") -> str:
        return dict(self.options).get(key, default)

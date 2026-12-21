# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.probe import Probe


@runtime_checkable
class ChannelInterface(Protocol):
    name: str

    ecosystem: str

    publisher: str

    branches: tuple[str, ...]

    definition: tuple[str, ...]

    excludes: str

    enabled: bool

    credential: str

    grace_hours: int

    runner: str

    probe: Probe | None

    probe_reason: str

    files: tuple[tuple[str, str], ...]

    workflow: str

    job: str

    remote: str

    push_branch: str

    commit_message: str

    upstream: str

    base: str

    branch_name: str

    pr_title: str

    pr_body: str

    assets: tuple[str, ...]

    commands: tuple[tuple[str, ...], ...]

    options: tuple[tuple[str, str], ...]

    def option(self, key: str, default: str = ...) -> str: ...

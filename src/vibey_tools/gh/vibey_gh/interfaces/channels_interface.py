# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams for the declared release-channel registry and its renderer (vibey ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ChannelErrorInterface(Protocol):
    @property
    def args(self) -> tuple[object, ...]: ...


@runtime_checkable
class ProbeInterface(Protocol):
    @property
    def url(self) -> str: ...

    @property
    def json(self) -> str: ...

    @property
    def pattern(self) -> str: ...

    @property
    def accept(self) -> str: ...


@runtime_checkable
class ChannelInterface(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def ecosystem(self) -> str: ...

    @property
    def publisher(self) -> str: ...

    @property
    def branches(self) -> tuple[str, ...]: ...

    @property
    def definition(self) -> tuple[str, ...]: ...

    @property
    def excludes(self) -> str: ...

    @property
    def enabled(self) -> bool: ...

    @property
    def credential(self) -> str: ...

    @property
    def grace_hours(self) -> int: ...

    @property
    def runner(self) -> str: ...

    @property
    def probe(self) -> ProbeInterface | None: ...

    @property
    def probe_reason(self) -> str: ...

    @property
    def files(self) -> tuple[tuple[str, str], ...]: ...

    @property
    def workflow(self) -> str: ...

    @property
    def job(self) -> str: ...

    @property
    def remote(self) -> str: ...

    @property
    def push_branch(self) -> str: ...

    @property
    def commit_message(self) -> str: ...

    @property
    def upstream(self) -> str: ...

    @property
    def base(self) -> str: ...

    @property
    def branch_name(self) -> str: ...

    @property
    def pr_title(self) -> str: ...

    @property
    def pr_body(self) -> str: ...

    @property
    def assets(self) -> tuple[str, ...]: ...

    @property
    def commands(self) -> tuple[tuple[str, ...], ...]: ...

    @property
    def options(self) -> tuple[tuple[str, str], ...]: ...

    def option(self, key: str, default: str = "") -> str: ...


@runtime_checkable
class ChannelRegistryInterface(Protocol):
    @property
    def source(self) -> Path: ...

    @property
    def repository(self) -> str: ...

    @property
    def governance_url(self) -> str: ...

    @property
    def governance_path(self) -> str: ...

    @property
    def release_tag(self) -> str: ...

    @property
    def release_url(self) -> str: ...

    @property
    def committer_name(self) -> str: ...

    @property
    def committer_email(self) -> str: ...

    @property
    def channels(self) -> tuple[ChannelInterface, ...]: ...

    def enabled_for(self, branch: str) -> tuple[ChannelInterface, ...]: ...

    def named(self, name: str) -> ChannelInterface: ...


@runtime_checkable
class ChannelRegistryLoaderInterface(Protocol):
    def load(self, path: Path) -> ChannelRegistryInterface: ...


@runtime_checkable
class ChannelRendererInterface(Protocol):
    def digests(self, artifacts: Path) -> dict[str, str]: ...

    def render_text(
        self,
        text: str,
        *,
        registry: ChannelRegistryInterface,
        channel: ChannelInterface,
        version: str,
        digests: Mapping[str, str],
        source: str = "<text>",
    ) -> str: ...

    def render_channel(
        self,
        registry: ChannelRegistryInterface,
        channel: ChannelInterface,
        *,
        version: str,
        artifacts: Path,
        root: Path,
        out: Path,
    ) -> tuple[Path, ...]: ...

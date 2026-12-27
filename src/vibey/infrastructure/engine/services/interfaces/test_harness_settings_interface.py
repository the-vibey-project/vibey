# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.env_name_patterns_interface import (
        EnvNamePatternsInterface,
    )


@runtime_checkable
class TestHarnessSettingsInterface(Protocol):
    """The harness's keys, resolved: paths, durations and patterns ready to use."""

    @property
    def backend(self) -> str: ...

    @property
    def state_dir(self) -> Path: ...

    @property
    def root(self) -> Path: ...

    @property
    def instance(self) -> str: ...

    @property
    def command(self) -> tuple[str, ...]: ...

    @property
    def coverage_command(self) -> tuple[str, ...]: ...

    @property
    def base_env(self) -> EnvNamePatternsInterface: ...

    @property
    def pass_env(self) -> EnvNamePatternsInterface: ...

    @property
    def database_env(self) -> str: ...

    @property
    def tree_exclude(self) -> tuple[str, ...]: ...

    @property
    def pass_ttl(self) -> timedelta: ...

    @property
    def fail_ttl(self) -> timedelta: ...

    @property
    def run_bound_seconds(self) -> int: ...

    @property
    def queue_wait_seconds(self) -> int: ...

    @property
    def wait_seconds(self) -> int: ...

    @property
    def output_tail_bytes(self) -> int: ...

    @property
    def retention(self) -> timedelta: ...

    @property
    def delivery_limit(self) -> int: ...

    @property
    def reconcile_interval_seconds(self) -> int: ...

    @property
    def route_engines(self) -> str: ...

    @property
    def engine_wait_seconds(self) -> int: ...

    @property
    def lock_path(self) -> Path: ...

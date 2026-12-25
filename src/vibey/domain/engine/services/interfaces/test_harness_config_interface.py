# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Protocol, runtime_checkable


@runtime_checkable
class TestHarnessConfigInterface(Protocol):
    """The `[test_harness]` table as the harness reads it, one property per key."""

    @property
    def backend(self) -> str: ...

    @property
    def state_dir(self) -> str | None: ...

    @property
    def root(self) -> str: ...

    @property
    def instance(self) -> str | None: ...

    @property
    def command(self) -> tuple[str, ...]: ...

    @property
    def coverage_command(self) -> tuple[str, ...]: ...

    @property
    def base_env(self) -> tuple[str, ...]: ...

    @property
    def pass_env(self) -> tuple[str, ...]: ...

    @property
    def database_env(self) -> str: ...

    @property
    def tree_exclude(self) -> tuple[str, ...]: ...

    @property
    def pass_ttl_seconds(self) -> int: ...

    @property
    def fail_ttl_seconds(self) -> int: ...

    @property
    def run_bound_seconds(self) -> int: ...

    @property
    def queue_wait_seconds(self) -> int: ...

    @property
    def wait_seconds(self) -> int: ...

    @property
    def output_tail_bytes(self) -> int: ...

    @property
    def retention_days(self) -> int: ...

    @property
    def delivery_limit(self) -> int: ...

    @property
    def reconcile_interval_seconds(self) -> int: ...

    @property
    def route_engines(self) -> str: ...

    @property
    def engine_wait_seconds(self) -> int: ...

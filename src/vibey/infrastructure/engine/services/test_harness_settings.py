# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import socket
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.test_route_mode import TestRouteMode
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.domain.engine.services.test_harness_config import TestHarnessConfig
from vibey.infrastructure.engine.services.instance_name import InstanceName
from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
    TestHarnessSettingsInterface,
)


@dataclass(frozen=True, slots=True)
class TestHarnessSettings(TestHarnessSettingsInterface):
    """`[test_harness]` as one run uses it: the environment beats the file, and the file beats
    the default (sub-doctrine 12.c).

    It resolves with no `vibey.toml` at all, because a push hook has none, and reads nothing
    from the filesystem.
    """

    __test__ = False

    backend: str
    state_dir: Path
    root: Path
    instance: str
    command: tuple[str, ...]
    coverage_command: tuple[str, ...]
    base_env: EnvNamePatterns
    pass_env: EnvNamePatterns
    database_env: str
    tree_exclude: tuple[str, ...]
    pass_ttl: timedelta
    fail_ttl: timedelta
    run_bound_seconds: int
    queue_wait_seconds: int
    wait_seconds: int
    output_tail_bytes: int
    retention: timedelta
    delivery_limit: int
    reconcile_interval_seconds: int
    route_engines: TestRouteMode
    engine_wait_seconds: int

    @property
    def lock_path(self) -> Path:
        return self.state_dir / "machine.lock"

    @classmethod
    def from_sources(
        cls,
        config: VibeyConfig | None,
        environ: Mapping[str, str],
        *,
        hostname: str | None = None,
    ) -> "TestHarnessSettings":
        keys = TestHarnessConfig() if config is None else config.test_harness
        for variable, key in (
            ("VIBEY_HARNESS_BACKEND", "backend"),
            ("VIBEY_HARNESS_STATE_DIR", "state_dir"),
            ("VIBEY_HARNESS_ROOT", "root"),
            ("VIBEY_HARNESS_INSTANCE", "instance"),
            ("VIBEY_HARNESS_WAIT_SECONDS", "wait_seconds"),
        ):
            value = environ.get(variable, "")
            if not value.strip():
                continue
            try:
                override: dict[str, Any] = {key: int(value) if key == "wait_seconds" else value}
                keys = replace(keys, **override)
            except (ConfigError, ValueError) as exc:
                raise ValueError(f"{variable}: {exc}") from exc
        home = Path(environ.get("HOME") or Path.home())
        return cls(
            backend=keys.backend,
            state_dir=cls._state_dir(keys.state_dir, environ, home),
            root=Path(keys.root),
            instance=keys.instance or InstanceName.sanitize(hostname or socket.gethostname()),
            command=keys.command,
            coverage_command=keys.coverage_command,
            base_env=EnvNamePatterns(keys.base_env),
            pass_env=EnvNamePatterns(keys.pass_env),
            database_env=keys.database_env,
            tree_exclude=keys.tree_exclude,
            pass_ttl=timedelta(seconds=keys.pass_ttl_seconds),
            fail_ttl=timedelta(seconds=keys.fail_ttl_seconds),
            run_bound_seconds=keys.run_bound_seconds,
            queue_wait_seconds=keys.queue_wait_seconds,
            wait_seconds=keys.wait_seconds,
            output_tail_bytes=keys.output_tail_bytes,
            retention=timedelta(days=keys.retention_days),
            delivery_limit=keys.delivery_limit,
            reconcile_interval_seconds=keys.reconcile_interval_seconds,
            route_engines=TestRouteMode(keys.route_engines),
            engine_wait_seconds=keys.engine_wait_seconds,
        )

    @staticmethod
    def _state_dir(configured: str | None, environ: Mapping[str, str], home: Path) -> Path:
        if configured is not None:
            if configured.startswith("~"):
                return Path(str(home) + configured[1:])
            return Path(configured)
        xdg = environ.get("XDG_STATE_HOME", "")
        base = Path(xdg) if xdg.startswith("/") else home / ".local" / "state"
        return base / "vibey" / "test-harness"

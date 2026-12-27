# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re
from dataclasses import dataclass

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.test_route_mode import TestRouteMode
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.domain.engine.services.interfaces.test_harness_config_interface import (
    TestHarnessConfigInterface,
)


@dataclass(frozen=True, slots=True)
class TestHarnessConfig(TestHarnessConfigInterface):
    """vibey.toml's `[test_harness]` table: how the machine's one test run at a time is run,
    bounded and remembered (sub-doctrine 8.e, ADR-0045 section 14).

    Every value is checked here, so one built in code is held to what one read from the file is.
    Paths are checked as strings: `domain/` imports no `pathlib`.
    """

    __test__ = False

    backend: str = "auto"
    state_dir: str | None = None
    root: str = "/"
    instance: str | None = None
    command: tuple[str, ...] = ("uv", "run", "--no-sync", "pytest")
    coverage_command: tuple[str, ...] = ("uv", "run", "--no-sync", "coverage")
    base_env: tuple[str, ...] = (
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "LANG",
        "LC_*",
        "TMPDIR",
        "TZ",
        "SHELL",
        "TERM",
        "XDG_*",
        "UV_*",
    )
    pass_env: tuple[str, ...] = (
        "VIBEY_TEST_*",
        "VIBEY_QUEUE_BACKEND",
        "VIBEY_ENGINE_INVOCATION",
        "PYTEST_ADDOPTS",
        # What a CI run depends on (#736): which shard of the suite to keep, and whether a gate
        # that cannot run fails or skips.
        "VIBEY_SHARD",
        "CI",
    )
    database_env: str = "VIBEY_TEST_DATABASE_URL"
    tree_exclude: tuple[str, ...] = (".hypothesis/",)
    pass_ttl_seconds: int = 86400
    fail_ttl_seconds: int = 900
    run_bound_seconds: int = 3600
    queue_wait_seconds: int = 3600
    wait_seconds: int = 7200
    output_tail_bytes: int = 65536
    retention_days: int = 14
    delivery_limit: int = 3
    reconcile_interval_seconds: int = 30
    route_engines: str = "queue"
    engine_wait_seconds: int = 110

    def __post_init__(self) -> None:
        if self._text("backend", self.backend) not in ("auto", "local", "rabbitmq"):
            raise self._error("backend", "must be auto, local or rabbitmq")
        if self.state_dir is not None and not self._text("state_dir", self.state_dir).startswith(
            ("/", "~")
        ):
            raise self._error("state_dir", "must start with / or ~")
        if not self._text("root", self.root).startswith("/"):
            raise self._error("root", "must start with /")
        if self.instance is not None and not re.fullmatch(
            r"[a-z0-9][a-z0-9-]{0,62}", self._text("instance", self.instance)
        ):
            raise self._error("instance", "must match [a-z0-9][a-z0-9-]{0,62}")
        for name in ("command", "coverage_command"):
            items = self._items(name, getattr(self, name))
            if not items or "" in items:
                raise self._error(name, "must be a non-empty list of non-empty strings")
        self._patterns("base_env", self.base_env)
        passed = self._patterns("pass_env", self.pass_env)
        if passed.matches("VIBEY_HARNESS_RUN") or any(
            pattern.startswith("VIBEY_HARNESS_") for pattern in passed.patterns
        ):
            raise self._error("pass_env", "must not pass the harness's own VIBEY_HARNESS_ names")
        database = self._text("database_env", self.database_env)
        if database and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", database):
            raise self._error("database_env", "must be empty or an environment variable name")
        if any(
            not item or item.startswith("/")
            for item in self._items("tree_exclude", self.tree_exclude)
        ):
            raise self._error("tree_exclude", "each entry must be a non-empty relative path")
        self._at_least("pass_ttl_seconds", 0)
        self._at_least("fail_ttl_seconds", 0)
        self._at_least("run_bound_seconds", 60)
        self._at_least("queue_wait_seconds", 1)
        self._at_least("wait_seconds", 1)
        self._at_least("output_tail_bytes", 1024, 10485760)
        self._at_least("retention_days", 1)
        self._at_least("delivery_limit", 1, 100)
        self._at_least("reconcile_interval_seconds", 1)
        try:
            mode = TestRouteMode.parse(self._text("route_engines", self.route_engines))
        except ValueError:
            raise self._error("route_engines", "must be off, locked or queue") from None
        object.__setattr__(self, "route_engines", mode.value)
        self._at_least("engine_wait_seconds", 1)

    def _at_least(self, name: str, low: int, high: int | None = None) -> None:
        value = getattr(self, name)
        if not isinstance(value, int) or isinstance(value, bool):
            raise self._error(name, f"must be an int, got {type(value).__name__}")
        if value < low or (high is not None and value > high):
            bounds = f"at least {low}" if high is None else f"between {low} and {high}"
            raise self._error(name, f"must be {bounds}")

    def _patterns(self, name: str, value: object) -> EnvNamePatterns:
        try:
            return EnvNamePatterns(self._items(name, value))
        except ValueError as exc:
            raise self._error(name, str(exc)) from None

    def _items(self, name: str, value: object) -> tuple[str, ...]:
        if not isinstance(value, tuple) or not all(isinstance(item, str) for item in value):
            raise self._error(name, "must be a list of strings")
        return value

    def _text(self, name: str, value: object) -> str:
        if not isinstance(value, str):
            raise self._error(name, f"must be a str, got {type(value).__name__}")
        return value

    @staticmethod
    def _error(name: str, message: str) -> ConfigError:
        return ConfigError(f"test_harness.{name}", message)

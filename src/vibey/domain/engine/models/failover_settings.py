# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import timedelta

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.services.failover import Failover


@dataclass(frozen=True, slots=True)
class FailoverSettings:
    """The `[failover]` keys (docs/reference/configuration.md). Every one is a key."""

    enabled: bool = True
    target_engine: str = Failover.DEFAULT_TARGET_ENGINE
    target_effort: Effort = Effort.ULTRA
    probe_interval: timedelta = Failover.DEFAULT_PROBE_INTERVAL
    # argv templates for the driver: {brief}, {cwd}, {run_id}, {session_id}, {prompt}
    sovereign_argv: tuple[str, ...] = (
        "gptossloop",
        "run",
        "{brief}",
        "--run-id",
        "{run_id}",
        "--cwd",
        "{cwd}",
    )
    sovereign_wind_down_argv: tuple[str, ...] = (
        "gptossloop",
        "wind-down",
        "{run_id}",
        "--cwd",
        "{cwd}",
    )
    probe_argv: tuple[str, ...] = (
        "claude",
        "-p",
        "Reply with the single word OK.",
        "--output-format",
        "json",
        "--max-turns",
        "1",
        # Only the person's own settings, and no MCP server but the ones named here (none):
        # the probe runs somewhere the worker chose, and what it finds there is code it
        # would run. Both flags are in `claude --help` (2.1.289).
        "--setting-sources",
        "user",
        "--strict-mcp-config",
    )
    resume_argv: tuple[str, ...] = ("claude", "-p", "--resume", "{session_id}", "{prompt}")

    def __post_init__(self) -> None:
        if self.probe_interval <= timedelta(0):
            raise ValueError("[failover] probe_interval_seconds must be positive")
        if not self.target_engine:
            raise ValueError("[failover] target_engine must name an engine")

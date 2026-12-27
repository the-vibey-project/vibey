# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True)
class SupervisorSettings:
    """`[supervisor]` in `vibey.toml` (docs/reference/configuration.md#supervisor).

    An empty path means the platform's default, which infrastructure resolves: vibey
    has no clock or home directory here."""

    log_dir: str = ""
    env_file: str = ""
    vibey: str = ""
    python: str = ""
    delivery: bool = True
    delivery_interval_seconds: int = 300
    restart_seconds: int = 30
    label_prefix: str = "dev.vibey"
    loops: tuple[str, ...] = ()
    """The loop services to supervise. Derived from the engine settings (service mode), never
    read from `[supervisor]`."""
    worker_args: tuple[str, ...] = ()
    delivery_args: tuple[str, ...] = ()
    required: bool = False
    state_sync: bool = False
    state_sync_interval_seconds: int = 300
    state_sync_env_file: str = ""
    state_sync_args: tuple[str, ...] = ()
    start_limit_interval_seconds: int = 600
    """systemd `StartLimitIntervalSec` of an `always` unit: the window its burst is counted in."""
    start_limit_burst: int = 5
    """systemd `StartLimitBurst` of an `always` unit: the starts in that window before systemd
    stops restarting it (a crash loop is stopped and said, never spun)."""

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Final


class SupervisorSupport:
    """The declared supervisor's host half (#1189): `[supervisor]` read from `vibey.toml`,
    the platform's default places, and the service manager asked what it runs.

    Reading is all this does to the service manager. Loading or unloading a unit is the
    operator's own `launchctl` / `systemctl --user` command, which `vibey supervisor
    install` prints (as `vibey driver timer` does, ADR-0070). The one exception is `vibey acp`,
    which loads its own hub and worker units in the user's domain under `[acp]`'s grant, through
    `infrastructure/acp/service_loader.py`, and names the commands here that unload them
    (`unload_commands`; ADR-0101).
    """

    LAUNCHD: Final = "launchd"

    SYSTEMD: Final = "systemd"

    PLATFORMS: Final = (LAUNCHD, SYSTEMD)

    ServiceRunner = Callable[[Sequence[str]], tuple[int, str]]

    """Runs a service-manager command: (exit code, stdout). Never a shell."""

    _STRINGS: Final = (
        "log_dir",
        "env_file",
        "vibey",
        "python",
        "label_prefix",
        "state_sync_env_file",
    )

    _INTEGERS: Final = (
        "delivery_interval_seconds",
        "restart_seconds",
        "state_sync_interval_seconds",
        "start_limit_interval_seconds",
        "start_limit_burst",
    )

    _BOOLEANS: Final = ("delivery", "required", "state_sync")

    _ARGV: Final = ("worker_args", "delivery_args", "state_sync_args")

    _KNOWN: Final = frozenset({*_STRINGS, *_INTEGERS, *_BOOLEANS, *_ARGV})

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which service manager keeps a declared unit alive: launchd or a systemd user instance."""

from __future__ import annotations

from vibey.infrastructure.gh.services.interfaces.service_scheduler_interface import (
    ServiceSchedulerInterface,
)


class ServiceScheduler(ServiceSchedulerInterface):
    """One rule for the runner and its heartbeat, so the two cannot disagree (10.e)."""

    LAUNCHD = "launchd"

    SYSTEMD = "systemd"

    def choose(self, declared: str, platform: str, what: str) -> tuple[str, str]:
        if declared:
            return declared, ""
        if platform == "darwin":
            return ServiceScheduler.LAUNCHD, ""
        if platform.startswith("linux"):
            return ServiceScheduler.SYSTEMD, ""
        return "", f"{what}; this platform is {platform}: set [runners] heartbeat_scheduler"

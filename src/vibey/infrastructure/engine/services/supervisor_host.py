# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import shlex
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from vibey.infrastructure.engine.models.supervisor_support import SupervisorSupport
from vibey.infrastructure.engine.services.interfaces.supervisor_host_interface import (
    SupervisorHostInterface,
)
from vibey.infrastructure.gh.services.heartbeat_timer import HeartbeatTimer


class SupervisorHost(SupervisorHostInterface):
    """Declared by `interfaces/supervisor_interface.py`. One platform's places, and its
    service manager's answer about one unit."""

    def __init__(
        self,
        platform: str,
        *,
        home: Path,
        environ: Mapping[str, str],
        uid: int,
        run: SupervisorSupport.ServiceRunner,
        temp_roots: Callable[[], tuple[Path, ...]] = HeartbeatTimer.temp_roots,
    ) -> None:
        if platform not in SupervisorSupport.PLATFORMS:
            raise ValueError(f"unknown platform {platform!r}: use launchd or systemd")
        self.platform = platform
        self._home = home
        self._environ = environ
        self._uid = uid
        self.uid = uid
        self._run = run
        self._temp_roots = temp_roots

    # --- where things live ------------------------------------------------------------

    def unit_dir(self) -> Path:
        if self.platform == SupervisorSupport.LAUNCHD:
            return self._home / "Library" / "LaunchAgents"
        return self._xdg("XDG_CONFIG_HOME", ".config") / "systemd" / "user"

    def unit_path(self, label: str, out: Path | None = None) -> Path:
        suffix = ".plist" if self.platform == SupervisorSupport.LAUNCHD else ".service"
        return (out or self.unit_dir()) / f"{label}{suffix}"

    def default_log_dir(self) -> Path:
        if self.platform == SupervisorSupport.LAUNCHD:
            return self._home / "Library" / "Logs" / "vibey"
        return self._xdg("XDG_STATE_HOME", ".local/state") / "vibey" / "logs"

    def default_env_file(self) -> Path:
        if self.platform == SupervisorSupport.LAUNCHD:
            return self._home / "Library" / "Application Support" / "vibey" / "supervisor.env"
        return self._xdg("XDG_CONFIG_HOME", ".config") / "vibey" / "supervisor.env"

    def volatile_roots(self) -> tuple[str, ...]:
        """Directories a reboot or the system empties -- vibey-gh's own list, so the
        heartbeat and the supervisor refuse the same places (10.h)."""
        return tuple(str(root) for root in self._temp_roots())

    # --- the service manager ------------------------------------------------------------

    def state(self, label: str) -> str:
        """`running`, `stopped` (loaded, no process), `not loaded`, or `unknown: ...`
        when the service manager could not be asked. Never a guess (10.f)."""
        try:
            if self.platform == SupervisorSupport.LAUNCHD:
                code, out = self._run(("launchctl", "print", f"gui/{self._uid}/{label}"))
                if code != 0:
                    return "not loaded"
                return "running" if "state = running" in out else "stopped"
            code, out = self._run(("systemctl", "--user", "is-active", f"{label}.service"))
        except OSError as exc:
            return f"unknown: {exc}"
        answer = out.strip()
        if answer == "active":
            return "running"
        return "not loaded" if answer in ("inactive", "unknown", "") else f"stopped ({answer})"

    def load_commands(self, labels: Sequence[str], units: Sequence[Path]) -> list[str]:
        """What the operator runs to load the units just written, and to restart one."""
        if self.platform == SupervisorSupport.LAUNCHD:
            domain = f"gui/{self._uid}"
            lines = [
                f"launchctl bootout {domain}/{label} 2>/dev/null; "
                f"launchctl bootstrap {domain} {shlex.quote(str(unit))}"
                for label, unit in zip(labels, units, strict=True)
            ]
            return [*lines, f"restart one with: launchctl kickstart -k {domain}/<label>"]
        services = " ".join(f"{label}.service" for label in labels)
        return [
            "systemctl --user daemon-reload",
            f"systemctl --user enable --now {services}",
            'loginctl enable-linger "$USER"  # keep them running with nobody logged in',
        ]

    def unload_commands(self, labels: Sequence[str]) -> list[str]:
        """What the operator runs to stop the units `vibey acp` loaded for good: the
        counterpart of `load_commands`, in the same user domain. On launchd that is `bootout`
        and the plist removed (else it loads again at the next login); on systemd,
        `disable --now`."""
        if self.platform == SupervisorSupport.LAUNCHD:
            # bootout alone lasts until the next login, when launchd loads every plist in
            # LaunchAgents again: the plist goes too.
            return [
                f"launchctl bootout gui/{self._uid}/{label}; "
                f"rm {shlex.quote(str(self.unit_path(label)))}"
                for label in labels
            ]
        services = " ".join(f"{label}.service" for label in labels)
        return [f"systemctl --user disable --now {services}"]

    def _xdg(self, key: str, fallback: str) -> Path:
        value = self._environ.get(key, "")
        return Path(value) if value.startswith("/") else self._home / fallback

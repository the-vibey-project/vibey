# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Mains or battery, from `pmset` on macOS and `/sys/class/power_supply` on Linux (#1178)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.interfaces.power_sampler_interface import (
    PowerSamplerInterface,
)


class PowerSampler(PowerSamplerInterface):
    """An answer the host does not give is None, never a guess."""

    BATTERY_STATUS: Final = ("pmset", "-g", "batt")
    SUPPLIES: Final = Path("/sys/class/power_supply")

    def __init__(
        self,
        system: str,
        *,
        runner: Callable[[tuple[str, ...]], str] | None = None,
        supplies: Path = SUPPLIES,
    ) -> None:
        self._linux = system == "Linux"
        self._runner = self._run_through_fit if runner is None else runner
        self._supplies = supplies

    @staticmethod
    def _run_through_fit(argv: tuple[str, ...]) -> str:
        """stdout of `argv`, or "": the fit calculus's own command runner."""
        return FitSupport._run(*argv)

    def on_ac(self) -> bool | None:
        return self._linux_mains() if self._linux else self._darwin_mains()

    def _darwin_mains(self) -> bool | None:
        first = self._runner(self.BATTERY_STATUS).partition("\n")[0]
        if "'AC Power'" in first:
            return True
        if "'Battery Power'" in first or "'UPS Power'" in first:
            return False
        return None

    def _linux_mains(self) -> bool | None:
        online = [
            self._read(supply / "online")
            for supply in sorted(self._supplies.glob("*"))
            if self._read(supply / "type") == "Mains"
        ]
        if "1" in online:
            return True
        return False if online and set(online) == {"0"} else None

    @staticmethod
    def _read(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8").strip()
        except OSError:
            return ""

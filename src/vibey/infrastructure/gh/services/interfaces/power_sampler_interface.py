# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether this machine is on mains power (#1178)."""

from __future__ import annotations

from typing import Protocol


class PowerSamplerInterface(Protocol):
    def on_ac(self) -> bool | None:
        """True on mains, False on a battery or UPS, None when the host does not say."""
        ...

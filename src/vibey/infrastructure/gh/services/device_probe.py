# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re

from vibey.infrastructure.gh.services.interfaces.device_probe_interface import DeviceProbeInterface


class DeviceProbe(DeviceProbeInterface):
    """What every platform's device probe shares: reading a labelled field from a report."""

    @staticmethod
    def field(text: str, label: str) -> str:
        match = re.search(rf"^\s*{re.escape(label)}:\s*(.+?)\s*$", text, re.MULTILINE)
        return match.group(1) if match else ""

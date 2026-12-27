# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Wazuh SIEM seam.

Mirrors `vibey/infrastructure/siem/wazuh.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface


@runtime_checkable
class WazuhSiemAdapterInterface(SiemPortInterface, Protocol):
    """The self-hosted Wazuh implementation of the SIEM port."""

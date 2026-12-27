# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Kannel SMS seam.

Mirrors `vibey/infrastructure/sms/kannel.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface


@runtime_checkable
class KannelSmsAdapterInterface(SmsPortInterface, Protocol):
    """The self-hosted Kannel implementation of the SMS port."""

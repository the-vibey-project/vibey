# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory SMS seam.

Mirrors `vibey/infrastructure/sms/in_memory.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from typing import Protocol, runtime_checkable

from vibey.application.engine.interfaces.sms import SmsPort


@runtime_checkable
class InMemorySmsInterface(SmsPort, Protocol):
    """The in-memory implementation of the SMS port."""

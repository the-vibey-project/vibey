# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Forward Email seam.

Mirrors `vibey/infrastructure/email/forward_email.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface


@runtime_checkable
class ForwardEmailAdapterInterface(EmailPortInterface, Protocol):
    """The SMTP implementation of the Email port."""

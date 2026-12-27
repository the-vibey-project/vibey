# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AcsEmailSender` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AcsEmailSenderInterface(Protocol):
    def send(
        self, *, to: list[str], subject: str, html_body: str, plain_text: str | None = ...
    ) -> str:
        """Send an email; returns message id on success."""
        ...

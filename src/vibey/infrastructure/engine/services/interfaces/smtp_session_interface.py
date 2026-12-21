# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from email.message import EmailMessage
from typing import Any, Protocol


class SmtpSessionInterface(Protocol):
    """One open SMTP connection: the calls the adapter makes on it, in the order it makes them."""

    def __enter__(self) -> SmtpSessionInterface: ...

    def __exit__(self, *exc: Any) -> Any: ...

    def ehlo(self) -> Any: ...

    def starttls(self) -> Any: ...

    def login(self, user: str, password: str) -> Any: ...

    def send_message(self, message: EmailMessage) -> Any: ...

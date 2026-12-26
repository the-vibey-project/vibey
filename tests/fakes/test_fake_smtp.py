# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory relay refuses what a real one refuses (#419)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

import pytest

from tests.fakes.smtp import InMemorySmtpServer


def _message(to: str) -> EmailMessage:
    message = EmailMessage()
    message["To"] = to
    return message


def test_starttls_is_refused_on_an_implicit_tls_connection() -> None:
    session = InMemorySmtpServer().implicit_tls("smtp", 465, timeout=1.0)

    with session, pytest.raises(smtplib.SMTPNotSupportedError):
        session.starttls()


def test_a_password_is_refused_in_the_clear_unless_the_relay_allows_it() -> None:
    with InMemorySmtpServer().plain("smtp", 587, timeout=1.0) as session:
        with pytest.raises(smtplib.SMTPNotSupportedError):
            session.login("u", "p")
        session.starttls()
        session.login("u", "p")
    with InMemorySmtpServer(require_tls_for_auth=False).plain("smtp", 25, timeout=1.0) as lax:
        lax.login("u", "p")


def test_a_wrong_password_is_refused() -> None:
    server = InMemorySmtpServer(accounts={"u": "right"})
    with server.implicit_tls("smtp", 465, timeout=1.0) as session:
        with pytest.raises(smtplib.SMTPAuthenticationError) as refused:
            session.login("u", "wrong")
        assert refused.value.smtp_code == 535
        session.login("u", "right")


def test_a_mailbox_holds_only_what_was_sent_to_it() -> None:
    server = InMemorySmtpServer()
    first, second = _message("a@example.org"), _message("b@example.org")
    with server.plain("smtp", 25, timeout=1.0) as session:
        session.send_message(first)
        session.send_message(second)

    assert server.mailbox("a@example.org") == [first]

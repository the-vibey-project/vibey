# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Email sender tests."""

from __future__ import annotations

import pytest

from tests.fakes.bootstrap_clients import InMemoryEmailClient
from vibey.infrastructure.bootstrap.repositories.email_client_factory import EmailClientFactory
from vibey.infrastructure.bootstrap.services.acs_email_sender import AcsEmailSender


def test_acs_email_sender_send(monkeypatch) -> None:
    pytest.importorskip("azure.communication.email")
    monkeypatch.setenv("ACS_CONNECTION_STRING", "endpoint=https://x/;accesskey=y")
    monkeypatch.setenv("ACS_SENDER_ADDRESS", "sender@example.com")
    client = InMemoryEmailClient()
    sender = AcsEmailSender(client_factory=client)
    msg_id = sender.send(to=["a@b.com"], subject="hi", html_body="<p>x</p>")
    assert msg_id == "msg-1"
    assert client.connection_strings == ["endpoint=https://x/;accesskey=y"]


def test_the_default_factory_builds_the_sdk_client() -> None:
    email = pytest.importorskip("azure.communication.email")
    client = EmailClientFactory().create("endpoint=https://x.example/;accesskey=eQ==")
    assert isinstance(client, email.EmailClient)

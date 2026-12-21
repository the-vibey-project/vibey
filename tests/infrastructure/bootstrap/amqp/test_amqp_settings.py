# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AmqpSettings` accepts only AMQP URLs and never shows a password."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings


def test_url_scheme_is_required() -> None:
    with pytest.raises(ValueError, match="must start with amqp:// or amqps://") as caught:
        AmqpSettings("http://user:s3cret@x")

    assert "s3cret" not in str(caught.value)
    assert AmqpSettings("amqp://x").url == "amqp://x"
    assert AmqpSettings("amqps://x").connection_name == "vibey"


def test_redacted_url_hides_the_password() -> None:
    settings = AmqpSettings("amqp://vibey:s3cret@broker:5672/%2F")

    assert settings.to_redacted_url() == "amqp://vibey:***@broker:5672/%2F"


@pytest.mark.parametrize("url", ["amqp://broker/", "amqp://vibey@broker/"])
def test_redacted_url_without_a_password_is_unchanged(url: str) -> None:
    assert AmqpSettings(url).to_redacted_url() == url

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


@pytest.mark.parametrize(
    "password", ["s3/cret", "s3?cret", "s3#cret", "s3:cr/et", "s3@cr#et", "[s3/cret"]
)
def test_an_unencoded_delimiter_in_the_password_never_leaks(password: str) -> None:
    redacted = AmqpSettings(f"amqps://vibey:{password}@broker:5672/vhost").to_redacted_url()

    assert "s3" not in redacted
    assert "cr" not in redacted
    assert redacted.startswith("amqps://")


def test_the_query_and_fragment_are_masked() -> None:
    redacted = AmqpSettings("amqp://broker/v?password=s3cret#s3cret").to_redacted_url()

    assert redacted == "amqp://broker/v?***#***"


def test_repr_never_shows_the_url() -> None:
    text = repr(AmqpSettings("amqp://vibey:s3cret@broker/"))

    assert "s3cret" not in text
    assert "connection_name" in text

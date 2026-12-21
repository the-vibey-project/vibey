# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[media]`: the media-provider declarations (plan section 14.2)."""

from typing import Any

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.media_config import MediaConfig


def _media(**table: Any) -> MediaConfig:
    return MediaConfig.from_data({"media": table})


def test_defaults_declare_nothing_paid_and_keep_the_sovereign_provider() -> None:
    config = MediaConfig.from_data({})
    assert config.generate is True
    assert config.allow_external is False
    assert config.max_cost_per_unit is None
    assert config.poll_seconds == 30
    assert config.providers == {}
    assert config.weight_of("placeholder") == 1


def test_a_provider_table_is_read_whole() -> None:
    config = _media(
        allow_external=True,
        max_cost_per_unit=0.5,
        poll_seconds=5,
        providers={
            "comfy": {
                "url": "http://127.0.0.1:8188",
                "weight": 3,
                "modalities": ["image", "video"],
                "output_formats": ["png", "mp4"],
                "long_running": False,
                "reference_input_limit": 2,
                "region": "lan",
                "retention_policy": "ephemeral",
                "safety_policy": "strict",
            },
            "hosted": {
                "url": "https://media.example.test",
                "external": True,
                "declared_paid": True,
                "cost_per_unit": 0.2,
                "token_env": "VIBEY_MEDIA_HOSTED_TOKEN",
            },
        },
    )
    comfy = config.providers["comfy"]
    assert (comfy.weight, comfy.modalities, comfy.long_running) == (
        3,
        ("image", "video"),
        False,
    )
    hosted = config.providers["hosted"]
    assert hosted.external and hosted.declared_paid and hosted.cost_per_unit == 0.2
    assert hosted.token_env == "VIBEY_MEDIA_HOSTED_TOKEN"
    assert config.weight_of("comfy") == 3
    assert config.weight_of("unknown") == 0
    assert config.allow_external and config.max_cost_per_unit == 0.5


def test_the_builtin_provider_takes_only_a_weight() -> None:
    assert _media(providers={"placeholder": {"weight": 4}}).weight_of("placeholder") == 4
    with pytest.raises(ConfigError, match="placeholder"):
        _media(providers={"placeholder": {"url": "http://x"}})


@pytest.mark.parametrize(
    ("table", "path"),
    [
        ({"generate": "yes"}, "media.generate"),
        ({"allow_external": 1}, "media.allow_external"),
        ({"max_cost_per_unit": -1}, "media.max_cost_per_unit"),
        ({"max_cost_per_unit": True}, "media.max_cost_per_unit"),
        ({"poll_seconds": 0}, "media.poll_seconds"),
        ({"poll_seconds": True}, "media.poll_seconds"),
        ({"mode": "hosted_first"}, "media.mode"),
        ({"surprise": 1}, "media.surprise"),
        ({"providers": []}, "media.providers"),
        ({"providers": {"Bad Id": {"url": "http://x"}}}, "media.providers"),
        ({"providers": {"p": "x"}}, "media.providers.p"),
        ({"providers": {"p": {}}}, "media.providers.p.url"),
        ({"providers": {"p": {"url": "ftp://x"}}}, "media.providers.p.url"),
        ({"providers": {"p": {"url": "http://x", "surprise": 1}}}, "media.providers.p.surprise"),
        ({"providers": {"p": {"url": "http://x", "weight": -1}}}, "media.providers.p.weight"),
        ({"providers": {"p": {"url": "http://x", "weight": True}}}, "media.providers.p.weight"),
        ({"providers": {"p": {"url": "http://x", "modalities": ["smell"]}}}, "media.providers.p"),
        ({"providers": {"p": {"url": "http://x", "modalities": []}}}, "media.providers.p"),
        ({"providers": {"p": {"url": "http://x", "output_formats": [3]}}}, "media.providers.p"),
        ({"providers": {"p": {"url": "http://x", "external": "no"}}}, "media.providers.p"),
        ({"providers": {"p": {"url": "http://x", "cost_per_unit": -1}}}, "media.providers.p"),
        ({"providers": {"p": {"url": "http://x", "token_env": "lower"}}}, "media.providers.p"),
        ({"providers": {"p": {"url": "https://x", "token_env": "HOME"}}}, "media.providers.p"),
        (
            {"providers": {"p": {"url": "https://x", "token_env": "VIBEY_MEDIA_OTHER_TOKEN"}}},
            "media.providers.p",
        ),
        (
            {"providers": {"p": {"url": "https://u:pw@x", "token_env": "VIBEY_MEDIA_P_TOKEN"}}},
            "media.providers.p",
        ),
        (
            {
                "providers": {
                    "p": {"url": "http://127.0.0.1@evil.test", "token_env": "VIBEY_MEDIA_P_TOKEN"}
                }
            },
            "media.providers.p",
        ),
        (
            {"providers": {"p": {"url": "http://192.168.1.2", "token_env": "VIBEY_MEDIA_P_TOKEN"}}},
            "media.providers.p",
        ),
        ({"providers": {"p": {"url": "http://x", "region": 5}}}, "media.providers.p.region"),
        (
            {"providers": {"p": {"url": "http://x", "reference_input_limit": -1}}},
            "media.providers.p",
        ),
    ],
)
def test_a_malformed_table_names_the_path(table: dict[str, Any], path: str) -> None:
    with pytest.raises(ConfigError) as caught:
        _media(**table)
    assert caught.value.path.startswith(path)


def test_a_cost_without_a_paid_declaration_is_refused() -> None:
    with pytest.raises(ConfigError, match="declared_paid"):
        _media(
            providers={
                "hosted": {"url": "https://h.example.test", "external": True, "cost_per_unit": 1}
            }
        )
    with pytest.raises(ConfigError, match="declared_paid"):
        _media(providers={"metered": {"url": "http://127.0.0.1:1", "cost_per_unit": 1}})


def test_a_hosted_provider_must_speak_https() -> None:
    with pytest.raises(ConfigError, match="https"):
        _media(providers={"h": {"url": "http://h.example.test", "external": True}})


def test_a_paid_declaration_needs_a_cost_to_declare() -> None:
    with pytest.raises(ConfigError, match="cost_per_unit"):
        _media(providers={"h": {"url": "https://h", "external": True, "declared_paid": True}})


def test_stored_media_that_is_not_a_table_is_refused() -> None:
    with pytest.raises(ConfigError, match="media"):
        MediaConfig.from_data({"media": []})


def test_parse_config_validates_media() -> None:
    parsed = Config.parse_config({"project": {"name": "x"}, "media": {"poll_seconds": 7}})
    assert parsed.media.poll_seconds == 7
    with pytest.raises(ConfigError, match="media.poll_seconds"):
        Config.parse_config({"project": {"name": "x"}, "media": {"poll_seconds": 0}})


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:9000",
        "http://127.0.0.1:9000/x",
        "http://[::1]:9000",
        "https://h.example.test",
    ],
)
def test_a_token_is_allowed_over_https_or_to_loopback(url: str) -> None:
    config = _media(providers={"p": {"url": url, "token_env": "VIBEY_MEDIA_P_TOKEN"}})
    assert config.providers["p"].token_env == "VIBEY_MEDIA_P_TOKEN"

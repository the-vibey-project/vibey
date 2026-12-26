# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The caller declares how the explorer fetches; an unusable policy is refused (#840)."""

from typing import Any

import pytest

from vibey.domain.explorer.models.fetch_policy import FetchPolicy


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"user_agent": "  "}, "fetch policy user_agent must identify the fetcher"),
        ({"user_agent": "bot\r\nX: 1"}, "fetch policy user_agent must identify the fetcher"),
        ({"requests_per_minute": 0.0}, "fetch policy requests_per_minute must be positive"),
        (
            {"requests_per_minute": float("nan")},
            "fetch policy requests_per_minute must be positive",
        ),
        ({"burst": 0}, "fetch policy burst must be at least 1"),
        ({"timeout_seconds": 0.0}, "fetch policy timeout_seconds must be positive"),
        ({"max_bytes": 0}, "fetch policy max_bytes must be at least 1"),
    ],
)
def test_an_unusable_policy_is_refused(changes: dict[str, Any], message: str) -> None:
    fields: dict[str, Any] = {
        "user_agent": "vibey-explorer",
        "requests_per_minute": 60.0,
        "burst": 1,
        "timeout_seconds": 1.0,
        "max_bytes": 1,
    }

    with pytest.raises(ValueError) as refused:
        FetchPolicy(**{**fields, **changes})

    assert str(refused.value) == message

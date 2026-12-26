# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a project's work came from, validated and put into a ledger payload (#839)."""

import pytest

from vibey.domain.engine.models.intake_source import IntakeSource
from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind

URL = "https://codeberg.org/o/r/issues/7"


def test_a_source_carries_its_url_kind_and_offer_as_payload() -> None:
    source = IntakeSource(URL, IntakeSourceKind.FORGE_ISSUE, "free")

    assert source.to_payload() == {"source_url": URL, "source_kind": "forge-issue", "offer": "free"}


def test_the_kind_defaults_to_other() -> None:
    assert IntakeSource(URL).to_payload() == {
        "source_url": URL,
        "source_kind": "other",
        "offer": "",
    }


@pytest.mark.parametrize(
    ("url", "offer", "message"),
    [
        ("ftp://x", "", "source url must be an http(s) URL: 'ftp://x'"),
        ("https://a b", "", "source url must be an http(s) URL: 'https://a b'"),
        ("https://" + "a" * 2041, "", "source url is longer than 2048 characters"),
        (URL, "x" * 501, "offer is longer than 500 characters"),
    ],
)
def test_an_unusable_source_is_refused(url: str, offer: str, message: str) -> None:
    with pytest.raises(ValueError) as refused:
        IntakeSource(url, offer=offer)

    assert str(refused.value) == message


def test_the_longest_url_and_offer_are_accepted() -> None:
    source = IntakeSource("http://" + "a" * 2041, offer="x" * 500)

    assert len(source.url) == 2048

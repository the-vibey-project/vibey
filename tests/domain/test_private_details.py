# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The catalogue of people's private details (sub-doctrine 7.c, SD-01 §1)."""

import pytest

from vibey.domain.engine.models.private_detail_class import PrivateDetailClass
from vibey.domain.engine.services.interfaces.private_detail_patterns_interface import (
    PrivateDetailPatternsInterface,
)
from vibey.domain.engine.services.private_detail_patterns import PrivateDetailPatterns
from vibey.domain.engine.services.private_details import PrivateDetails
from vibey.domain.engine.services.publication_policy import PublicationPolicy

PATTERNS = PrivateDetailPatterns()


def test_an_email_is_found_with_its_offsets() -> None:
    text = "mail jane.doe@example.org now"
    (match,) = PATTERNS.find(text)
    assert match.detail_class is PrivateDetailClass.EMAIL
    assert text[match.start : match.end] == "jane.doe@example.org"


@pytest.mark.parametrize(
    "address",
    [
        "noreply@anthropic.com",
        "No-Reply@example.org",
        "12345678+vibey-bot@users.noreply.github.com",
        "git@github.com",
    ],
)
def test_public_addresses_are_not_private_details(address: str) -> None:
    assert PATTERNS.find(address) == ()


def test_the_public_address_list_is_a_constructor_parameter() -> None:
    strict = PrivateDetailPatterns(public_addresses=())
    (match,) = strict.find("noreply@anthropic.com")
    assert match.detail_class is PrivateDetailClass.EMAIL


@pytest.mark.parametrize(
    "number",
    ["+14155550132", "+442071838750", "(415) 555-0132", "415-555-0132", "+1 415.555.0132"],
)
def test_e164_and_north_american_phone_numbers_are_found(number: str) -> None:
    (match,) = PATTERNS.find(f"call {number} today")
    assert match.detail_class is PrivateDetailClass.PHONE
    assert f"call {number} today"[match.start : match.end] == number


@pytest.mark.parametrize(
    "address", ["1600 Pennsylvania Avenue", "221B Baker Street", "10 Downing St."]
)
def test_street_addresses_are_found(address: str) -> None:
    (match,) = PATTERNS.find(f"lives at {address} ok")
    assert match.detail_class is PrivateDetailClass.STREET_ADDRESS
    assert f"lives at {address} ok"[match.start : match.end] == address


@pytest.mark.parametrize(
    "text",
    [
        "2026-09-22T15:10:00Z",
        "2026-09-22",
        "550e8400-e29b-41d4-a716-446655440000",
        "d3b4a3886f1e2c9b0a7d5e4f3c2b1a0987654321",
        "3.0.0",
        "src/vibey/cli/main.py:1059-1150",
        "10.0.0.1",
        "port 5432",
        "PR #391",
        "123-456-7890",
        "cost 0.0125 usd",
        "user@localhost",
    ],
)
def test_look_alikes_are_not_private_details(text: str) -> None:
    assert PATTERNS.find(text) == ()


@pytest.mark.parametrize(
    "key", ["email", "Email", "author_email", "phone_number", "home_address", "zip_code"]
)
def test_private_detail_key_names_match(key: str) -> None:
    assert PATTERNS.is_private_key(key)


@pytest.mark.parametrize(
    "key", ["ip_address", "bind_address", "emailed_at", "telemetry", "phone_home"]
)
def test_private_detail_key_names_are_anchored(key: str) -> None:
    assert not PATTERNS.is_private_key(key)


def test_overlapping_matches_keep_the_earliest_longest() -> None:
    text = "+1 415.555.0132"
    (match,) = PATTERNS.find(text)
    assert match.detail_class is PrivateDetailClass.PHONE
    assert (match.start, match.end) == (0, len(text))


def test_a_phone_shaped_local_part_overlaps_an_email_and_the_longer_one_wins() -> None:
    text = "415-555-0132@example.org"
    (match,) = PATTERNS.find(text)
    assert match.detail_class is PrivateDetailClass.EMAIL
    assert (match.start, match.end) == (0, len(text))
    assert PATTERNS.replace(text, "X") == ("X", (PrivateDetailClass.EMAIL,))


def test_replace_reports_classes_in_order_of_first_occurrence() -> None:
    result = PATTERNS.replace("call +14155550132 or jane@example.org", "[REDACTED]")
    assert result == (
        "call [REDACTED] or [REDACTED]",
        (PrivateDetailClass.PHONE, PrivateDetailClass.EMAIL),
    )
    text, classes = PATTERNS.replace("a@b.org, c@d.org and 415-555-0132", "X")
    assert text == "X, X and X"
    assert classes == (PrivateDetailClass.EMAIL, PrivateDetailClass.PHONE)


def test_replace_without_a_match_returns_the_text_unchanged() -> None:
    assert PATTERNS.replace("nothing private here", "X") == ("nothing private here", ())


def test_the_publication_policy_shares_the_email_pattern() -> None:
    assert PublicationPolicy._EMAIL is PrivateDetails.EMAIL_PATTERN


def test_the_default_patterns_satisfy_their_interface() -> None:
    assert isinstance(PrivateDetails.private_details(), PrivateDetailPatternsInterface)
    assert isinstance(PATTERNS, PrivateDetailPatternsInterface)

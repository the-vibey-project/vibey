# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A discovered candidate keeps its provenance, in the intake's own vocabulary (#836)."""

from datetime import UTC, datetime
from typing import Any

import pytest

from vibey.domain.engine.models.intake_source import IntakeSource
from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind
from vibey.domain.explorer.models.candidate import Candidate

URL = "https://codeberg.org/o/r/issues/7"


def _candidate(**changes: Any) -> Candidate:
    fields: dict[str, Any] = {
        "source_url": URL,
        "source_kind": IntakeSourceKind.BOUNTY,
        "title": "Add a --json flag",
        "asks": "machine-readable output",
    }
    return Candidate(**{**fields, **changes})


def test_a_candidate_keeps_its_provenance() -> None:
    found = datetime(2026, 9, 1, tzinfo=UTC)

    candidate = _candidate(offer="0.001 BTC", repository="o/r", found_at=found)

    assert (candidate.source_url, candidate.source_kind, candidate.title) == (
        URL,
        IntakeSourceKind.BOUNTY,
        "Add a --json flag",
    )
    assert (candidate.asks, candidate.offer, candidate.repository, candidate.found_at) == (
        "machine-readable output",
        "0.001 BTC",
        "o/r",
        found,
    )


def test_a_source_kind_given_as_its_value_becomes_the_intake_kind() -> None:
    assert _candidate(source_kind="help-wanted").source_kind is IntakeSourceKind.HELP_WANTED


@pytest.mark.parametrize(("offer", "extra"), [("", ()), ("free", ("--offer", "free"))])
def test_intake_arguments_are_the_flags_vibey_new_accepts(
    offer: str, extra: tuple[str, ...]
) -> None:
    arguments = _candidate(offer=offer).to_intake_arguments()

    assert arguments == ("--source-url", URL, "--source-kind", "bounty", *extra)


def test_the_longest_bounds_are_the_ones_the_intake_accepts() -> None:
    candidate = _candidate(
        source_url="http://" + "a" * 2041,
        title="t" * 300,
        asks="a" * 2000,
        offer="o" * 500,
        repository="group/sub/name",
    )

    source = IntakeSource(candidate.source_url, candidate.source_kind, candidate.offer)

    assert source.offer == candidate.offer


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"source_url": "ftp://x"}, "candidate source_url must be an http(s) URL: 'ftp://x'"),
        (
            {"source_url": "https://a b"},
            "candidate source_url must be an http(s) URL: 'https://a b'",
        ),
        (
            {"source_url": "https://" + "a" * 2041},
            "candidate source_url is longer than 2048 characters",
        ),
        (
            {"source_kind": "rumour"},
            "candidate source_kind must be one of forge-issue, help-wanted, bounty, proposal,"
            " other: 'rumour'",
        ),
        ({"title": "  "}, "candidate title is empty"),
        ({"title": "t" * 301}, "candidate title is longer than 300 characters"),
        ({"asks": "a" * 2001}, "candidate asks is longer than 2000 characters"),
        ({"offer": "o" * 501}, "candidate offer is longer than 500 characters"),
        *[
            (
                {"repository": bad},
                f"candidate repository must be a forge namespace such as 'owner/name': {bad!r}",
            )
            for bad in ("name", "/o/r", "o/r/", "o//r", "o /r")
        ],
        ({"found_at": datetime(2026, 9, 1)}, "candidate found_at must be timezone-aware"),
    ],
)
def test_an_unusable_candidate_is_refused(changes: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError) as refused:
        _candidate(**changes)

    assert str(refused.value) == message

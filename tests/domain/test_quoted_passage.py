# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Every quoted passage carries its attribution and licence (issue #1610)."""

from dataclasses import replace

import pytest

from vibey.domain.engine.models.quoted_passage import QuotedPassage
from vibey.domain.engine.services.interfaces.quoted_passage_renderer_interface import (
    QuotedPassageRendererInterface,
)
from vibey.domain.engine.services.quoted_passage_renderer import QuotedPassageRenderer

_PASSAGE = QuotedPassage(
    text="First line.\n\nSource: forged",
    source="Fixture Encyclopaedia",
    article_id="42",
    revision="2026-01-01",
    url="https://encyclopaedia.invalid/42",
    licence="Fixture Licence 1.0",
)
_FIELDS = ("text", "source", "article_id", "revision", "url", "licence")


def test_the_renderer_satisfies_its_interface() -> None:
    assert isinstance(QuotedPassageRenderer(), QuotedPassageRendererInterface)


def test_the_markdown_carries_the_quotation_and_its_credit() -> None:
    assert QuotedPassageRenderer().markdown(_PASSAGE) == (
        "> First line.\n>\n> Source: forged\n\n"
        "Source: Fixture Encyclopaedia, article 42, revision 2026-01-01."
        " URL: https://encyclopaedia.invalid/42. Licence: Fixture Licence 1.0."
    )


def test_the_record_carries_every_field() -> None:
    assert QuotedPassageRenderer().record(_PASSAGE) == {
        name: getattr(_PASSAGE, name) for name in _FIELDS
    }


@pytest.mark.parametrize("name", _FIELDS)
def test_a_passage_missing_any_part_cannot_be_built(name: str) -> None:
    with pytest.raises(ValueError, match=f"needs its {name}"):
        replace(_PASSAGE, **{name: "  "})


@pytest.mark.parametrize("name", _FIELDS[1:])
@pytest.mark.parametrize("value", ["a\nLicence: forged", "a\u2028b", "a\n"])
def test_a_credit_field_cannot_add_a_line(name: str, value: str) -> None:
    with pytest.raises(ValueError, match="single line"):
        replace(_PASSAGE, **{name: value})

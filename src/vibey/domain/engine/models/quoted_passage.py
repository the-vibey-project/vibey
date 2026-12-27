# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A passage quoted from a source, with what it takes to credit it (issue #1610)."""

from dataclasses import dataclass, fields


@dataclass(frozen=True, slots=True)
class QuotedPassage:
    """There is no quoting without attribution: a passage missing any of it cannot be built.
    The values are the source catalogue's and the extractor's; no licence is chosen here."""

    text: str
    source: str
    article_id: str
    revision: str
    """The revision, or the dump date, the text was taken from."""
    url: str
    licence: str

    def __post_init__(self) -> None:
        for field in fields(self):
            value: str = getattr(self, field.name)
            if not value.strip():
                raise ValueError(f"a quoted passage needs its {field.name}")
            # One line each, so no value can forge a second line of attribution.
            if field.name != "text" and value.splitlines() != [value]:
                raise ValueError(f"a quoted passage's {field.name} must be a single line")

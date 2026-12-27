# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import asdict, dataclass, fields


@dataclass(frozen=True, slots=True)
class CorpusPassage:
    """One quoted passage. Every field below `text` is what 10.q requires it to carry."""

    text: str
    source: str
    article_id: str
    revision_id: str
    revision_date: str
    title: str
    url: str
    licence: str
    licence_url: str
    share_alike: bool
    attribution: str

    def __post_init__(self) -> None:
        # There is no quoting without attribution (#1610), and no value may forge a second
        # line of it: everything but the quoted text is one non-blank line.
        for field in fields(self):
            value = getattr(self, field.name)
            if not isinstance(value, str):
                continue  # `share_alike` is a yes or a no
            if not value.strip():
                raise ValueError(f"a corpus passage needs its {field.name}")
            if field.name != "text" and value.splitlines() != [value]:
                raise ValueError(f"a corpus passage's {field.name} must be a single line")

    def to_payload(self) -> dict[str, object]:
        return asdict(self)

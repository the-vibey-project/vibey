# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import asdict, dataclass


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

    def to_payload(self) -> dict[str, object]:
        return asdict(self)

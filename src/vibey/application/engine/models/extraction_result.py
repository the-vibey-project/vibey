# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.application.engine.models.extracted_event import ExtractedEvent


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    events: tuple[ExtractedEvent, ...]
    reused_ids: Mapping[str, str] = field(default_factory=dict)
    """text (as given by the agent) -> the existing item_id it deduped to."""

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VerdictExtraction` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.extraction_result import ExtractionResult
    from vibey.application.engine.models.open_item_ref import OpenItemRef


@runtime_checkable
class VerdictExtractionInterface(Protocol):
    @staticmethod
    def normalize_text(text: str) -> str:
        """Lowercased, punctuation-stripped, whitespace-collapsed -- enough to catch an agent rewording the same question, not so aggressive that two different questions collide."""
        ...

    @staticmethod
    def extract_events(
        verdict: Mapping[str, object], *, open_items: Sequence[OpenItemRef], now: datetime
    ) -> ExtractionResult: ...

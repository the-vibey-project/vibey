# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.services.interfaces.outcome_vocabulary_interface import (
    OutcomeVocabularyInterface,
)
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome


@dataclass(frozen=True)
class OutcomeVocabulary(OutcomeVocabularyInterface):
    """The closed vocabulary (`OutcomeVocabularyInterface`, by shape: a frozen dataclass
    cannot inherit a protocol's read-only properties). Constructor arguments default to this module's tables, so an
    adopter with more lanes or codes constructs its own rather than editing these."""

    lanes: Mapping[str, str] = field(default_factory=lambda: dict(ReviewOutcome.LANES))
    verdicts: tuple[str, ...] = ReviewOutcome.VERDICTS
    codes: Mapping[str, str] = field(default_factory=lambda: dict(ReviewOutcome.CODES))

    def describe(self, code: str) -> str:
        return self.codes.get(code, f"not in the vocabulary: {code!r}")

    def problems(self, record: Mapping[str, Any]) -> list[str]:
        said = [f"missing {name!r}" for name in ReviewOutcome._REQUIRED if name not in record]
        schema = record.get("schema")
        if "schema" in record and schema not in (
            ReviewOutcome.LANE_SCHEMA,
            ReviewOutcome.OUTCOME_SCHEMA,
        ):
            said.append(f"schema {schema!r} is not a review record")
        for name, allowed in (
            ("lane", self.lanes),
            ("code", self.codes),
            ("verdict", self.verdicts),
        ):
            if name in record and record[name] not in allowed:
                said.append(f"{name} {record[name]!r} is not in the vocabulary")
        return said

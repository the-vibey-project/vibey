# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.research_on_unavailable import ResearchOnUnavailable
from vibey.domain.engine.services.research_gap import ResearchGap


@dataclass(frozen=True, slots=True)
class DesignResearchConfig:
    """`[design.research]`: what a research job does when no evidence can be obtained.

    `gate` (the default) parks a `research_evidence` gate for a person, as research always
    has. `record_gap` records the topic as not researched -- a `ResearchGapRecorded` event
    and a statement in the spec, never an invented source -- and lets DESIGN proceed
    (domain/research_gap.py). Evidence that exists is used either way, and evidence that
    exists but cannot be attributed still parks for a person.
    """

    on_unavailable: ResearchOnUnavailable = ResearchGap.DEFAULT_RESEARCH_ON_UNAVAILABLE

    @classmethod
    def from_table(cls, table: dict[str, Any], path: str) -> "DesignResearchConfig":
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a [design.research] key")
        value = table.get("on_unavailable", ResearchGap.DEFAULT_RESEARCH_ON_UNAVAILABLE.value)
        choices = tuple(policy.value for policy in ResearchOnUnavailable)
        if not isinstance(value, str) or value not in choices:
            raise ConfigError(f"{path}.on_unavailable", f"must be one of {choices}, got {value!r}")
        return cls(on_unavailable=ResearchOnUnavailable(value))

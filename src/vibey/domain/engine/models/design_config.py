# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.design_interview_config import DesignInterviewConfig
from vibey.domain.engine.models.design_research_config import DesignResearchConfig


@dataclass(frozen=True, slots=True)
class DesignConfig:
    """`[design]`: how the DESIGN phase's own protocol behaves (not which engines run it,
    which is `[phases.design]`) -- how the interview declares its defaults
    (`[design.interview]`), what research does without evidence (`[design.research]`)
    and the local corpus it reads (`[design.corpus]`)."""

    interview: DesignInterviewConfig = field(default_factory=DesignInterviewConfig)
    research: DesignResearchConfig = field(default_factory=DesignResearchConfig)

    corpus: CorpusConfig = field(default_factory=CorpusConfig)

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "DesignConfig":
        """Read `[design]` from a whole parsed document or a project's stored config.
        Needs nothing else in it, so the interview handler can read its policy from the
        stored record without the `[project]` table a whole-document parse demands."""
        from vibey.domain.engine.services.config import Config

        table = Config._optional(dict(data), "design", "design", dict, {})
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"design.{unknown[0]}", "is not a [design] table")
        interview = Config._optional(table, "interview", "design.interview", dict, {})
        research = Config._optional(table, "research", "design.research", dict, {})
        corpus = Config._optional(table, "corpus", "design.corpus", dict, {})
        return cls(
            interview=DesignInterviewConfig.from_table(interview, "design.interview"),
            research=DesignResearchConfig.from_table(research, "design.research"),
            corpus=CorpusConfig.from_table(corpus, "design.corpus"),
        )

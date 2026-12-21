# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class VisualConfig:
    """`[visual]` (plan section 14.4): how the visual stage's review behaves.

    `max_regenerations` bounds how many times one asset may be regenerated (each is a new
    revision, and each paid one is reserved against the cycle cap), so a review that never
    settles cannot spend without end; `0` turns regeneration off. `max_feedback_chars`
    bounds the feedback folded into a regenerated prompt. `require_assets_accepted` is the
    visual-ready guard's evidence check: `vibey visual accept` needs every asset accepted
    or waived; a person can still waive the whole stage explicitly.
    """

    max_regenerations: int = Config.DEFAULT_VISUAL_MAX_REGENERATIONS
    max_feedback_chars: int = Config.DEFAULT_VISUAL_MAX_FEEDBACK_CHARS
    require_assets_accepted: bool = True

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "VisualConfig":
        raw = data.get("visual")
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("visual", "must be a table")
        table = dict(raw)
        unknown = sorted(set(table) - set(Config.VISUAL_KEYS))
        if unknown:
            raise ConfigError(f"visual.{unknown[0]}", "is not a [visual] key")
        regenerations = table.get("max_regenerations", Config.DEFAULT_VISUAL_MAX_REGENERATIONS)
        if type(regenerations) is not int or regenerations < 0:
            raise ConfigError("visual.max_regenerations", "must be a non-negative integer")
        feedback = table.get("max_feedback_chars", Config.DEFAULT_VISUAL_MAX_FEEDBACK_CHARS)
        if type(feedback) is not int or feedback < 1:
            raise ConfigError("visual.max_feedback_chars", "must be an integer of at least 1")
        return cls(
            max_regenerations=regenerations,
            max_feedback_chars=feedback,
            require_assets_accepted=Config._optional(
                table, "require_assets_accepted", "visual.require_assets_accepted", bool, True
            ),
        )

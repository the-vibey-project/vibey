# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from vibey.domain.engine.models.build_slicing_config import BuildSlicingConfig
from vibey.domain.engine.models.config_error import ConfigError


@dataclass(frozen=True, slots=True)
class BuildConfig:
    """`[build]`: how the BUILD phase plans its work (not which engines run it, which is
    `[phases.build]`)."""

    slicing: BuildSlicingConfig = field(default_factory=BuildSlicingConfig)
    review_plan: bool = False
    """Hold BUILD after planning until a person has seen the plan and its commands."""

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "BuildConfig":
        """Read `[build]` from a whole parsed document or a project's stored config; needs
        nothing else in it."""
        from vibey.domain.engine.services.config import Config

        table = Config._optional(dict(data), "build", "build", dict, {})
        unknown = sorted(set(table) - set(cls.__dataclass_fields__))
        if unknown:
            raise ConfigError(f"build.{unknown[0]}", "is not a [build] table")
        slicing = Config._optional(table, "slicing", "build.slicing", dict, {})
        review_plan = table.get("review_plan", False)
        if not isinstance(review_plan, bool):
            raise ConfigError("build.review_plan", "must be a boolean")
        return cls(
            slicing=BuildSlicingConfig.from_table(slicing, "build.slicing"),
            review_plan=review_plan,
        )

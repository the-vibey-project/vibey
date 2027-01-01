# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from typing import Any, ClassVar

from vibey.domain.engine.models.build_slicing_config import BuildSlicingConfig
from vibey.domain.engine.models.config_error import ConfigError


@dataclass(frozen=True, slots=True)
class BuildConfig:
    """`[build]`: how the BUILD phase plans its work (not which engines run it, which is
    `[phases.build]`)."""

    DEFAULT_SHARED_FILE_ITEMS: ClassVar[int] = 3

    slicing: BuildSlicingConfig = field(default_factory=BuildSlicingConfig)
    review_plan: bool = False
    """Hold BUILD after planning until a person has seen the plan and its commands."""
    shared_file_items: int = DEFAULT_SHARED_FILE_ITEMS
    """A file more than this many items plan is one everything adds to, and does not chain."""
    shared_files: tuple[str, ...] = ()
    """Glob patterns for files that never chain items, however few plan them."""
    rerun_failed_gates: bool = True
    """Run a failed post-merge gate once more before buying a repair for it."""

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "BuildConfig":
        """Read `[build]` from a whole parsed document or a project's stored config; needs
        nothing else in it."""
        from vibey.domain.engine.services.config import Config

        table = Config._optional(dict(data), "build", "build", dict, {})
        unknown = sorted(set(table) - {known.name for known in fields(cls)})
        if unknown:
            raise ConfigError(f"build.{unknown[0]}", "is not a [build] table")
        slicing = Config._optional(table, "slicing", "build.slicing", dict, {})
        review_plan = table.get("review_plan", False)
        if not isinstance(review_plan, bool):
            raise ConfigError("build.review_plan", "must be a boolean")
        limit = table.get("shared_file_items", cls.DEFAULT_SHARED_FILE_ITEMS)
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ConfigError("build.shared_file_items", "must be an integer, at least 1")
        patterns = table.get("shared_files", [])
        if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
            raise ConfigError("build.shared_files", "must be a list of strings")
        rerun = table.get("rerun_failed_gates", True)
        if not isinstance(rerun, bool):
            raise ConfigError("build.rerun_failed_gates", "must be a boolean")
        return cls(
            rerun_failed_gates=rerun,
            slicing=BuildSlicingConfig.from_table(slicing, "build.slicing"),
            review_plan=review_plan,
            shared_file_items=limit,
            shared_files=tuple(patterns),
        )

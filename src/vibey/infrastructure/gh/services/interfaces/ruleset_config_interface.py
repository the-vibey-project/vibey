# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.config_record_interface import (
    ConfigRecordInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.merge_queue_config import MergeQueueConfig


@runtime_checkable
class RulesetConfigInterface(ConfigRecordInterface, Protocol):
    required_checks: tuple[str, ...]

    required_approvals: int

    merge_queue: MergeQueueConfig

    minimum_coverage: int | float | None

    max_coverage_drop: int | float | None

    @property
    def declares_code_coverage(self) -> bool: ...

    absent_rules: tuple[str, ...]

    @property
    def declared_rule_types(self) -> set[str]: ...

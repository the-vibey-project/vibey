# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MergeQueueConfig:
    """The merge queue declared for one permanent branch (ADR-0036).

    All seven of GitHub's `merge_queue` parameters are fields, because the API requires
    all seven and a value hard-coded here would be a decision taken away from the next
    adopter, silently (ADR-0018). The defaults are the shape this repository runs, not a
    claim about anyone else's branch flow.

    `enabled` defaults to false. A merge queue changes when and how every merge happens
    for everyone who uses the repository, and switching that on by upgrading a tool would
    be a behaviour change nobody asked for.
    """

    enabled: bool = False
    merge_method: str = "SQUASH"
    grouping_strategy: str = "ALLGREEN"
    check_response_timeout_minutes: int = 60
    max_entries_to_build: int = 5
    max_entries_to_merge: int = 5
    min_entries_to_merge: int = 1
    min_entries_to_merge_wait_minutes: int = 5

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if self.merge_method not in InfrastructureGhConfig.MERGE_QUEUE_MERGE_METHODS:
            raise ValueError(
                "rulesets.merge_queue.merge_method must be one of "
                f"{', '.join(InfrastructureGhConfig.MERGE_QUEUE_MERGE_METHODS)}, got {self.merge_method!r}"
            )
        if self.grouping_strategy not in InfrastructureGhConfig.MERGE_QUEUE_GROUPING_STRATEGIES:
            raise ValueError(
                "rulesets.merge_queue.grouping_strategy must be one of "
                f"{', '.join(InfrastructureGhConfig.MERGE_QUEUE_GROUPING_STRATEGIES)}, got {self.grouping_strategy!r}"
            )
        for name, value, low, high in (
            ("check_response_timeout_minutes", self.check_response_timeout_minutes, 1, 360),
            ("max_entries_to_build", self.max_entries_to_build, 1, 100),
            ("max_entries_to_merge", self.max_entries_to_merge, 1, 100),
            ("min_entries_to_merge", self.min_entries_to_merge, 1, 100),
            ("min_entries_to_merge_wait_minutes", self.min_entries_to_merge_wait_minutes, 0, 360),
        ):
            if not low <= value <= high:
                raise ValueError(
                    f"rulesets.merge_queue.{name} must be between {low} and {high}, got {value}"
                )
        if self.min_entries_to_merge > self.max_entries_to_merge:
            # A floor above the ceiling is a queue that can never merge a group: it would
            # wait for more entries than it is ever allowed to take.
            raise ValueError(
                "rulesets.merge_queue.min_entries_to_merge must not exceed max_entries_to_merge"
            )

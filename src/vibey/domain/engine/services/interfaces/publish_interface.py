# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Publish` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.publish_decision import PublishDecision
    from vibey.domain.engine.models.publish_target import PublishTarget
    from vibey.domain.engine.services.interfaces.publish_config_interface import (
        PublishConfigInterface,
    )
    from vibey.domain.engine.services.interfaces.publish_plan_interface import PublishPlanInterface


@runtime_checkable
class PublishInterface(Protocol):
    @staticmethod
    def slug(name: str) -> str:
        """A repository name from a project name: lower case, runs of anything else become '-'."""
        ...

    @staticmethod
    def default_plan(
        *,
        project_name: str,
        objective: str,
        criteria: Sequence[str],
        cycle: int,
        target: PublishTarget,
        config: PublishConfigInterface,
    ) -> PublishPlanInterface:
        """The proposal: private and a draft unless the project's settings say otherwise."""
        ...

    @staticmethod
    def decide(plan: PublishPlanInterface, answer: Mapping[str, object] | None) -> PublishDecision:
        """Apply a `publish_interview` answer to the proposal."""
        ...

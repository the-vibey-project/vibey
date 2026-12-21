# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GitHubPublisher` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.publish_result import PublishResult
    from vibey.domain.engine.models.publish_target import PublishTarget
    from vibey.domain.engine.services.interfaces.publish_plan_interface import PublishPlanInterface


@runtime_checkable
class GitHubPublisherInterface(Protocol):
    async def problem(self) -> str | None: ...

    async def inspect(self, repo_path: Path, *, branch: str, remote: str) -> PublishTarget: ...

    async def publish(self, plan: PublishPlanInterface, *, repo_path: Path) -> PublishResult: ...

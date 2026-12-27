# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Declares `DispatchPublisher`: one job dispatch to the broker, confirmed."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.job_dispatch import JobDispatch


@runtime_checkable
class DispatchPublisherInterface(Protocol):
    async def publish(self, dispatch: "JobDispatch") -> None: ...

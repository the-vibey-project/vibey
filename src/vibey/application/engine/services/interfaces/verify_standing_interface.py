# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.defer import Defer
    from vibey.application.engine.models.success import Success


@runtime_checkable
class VerifyStandingInterface(Protocol):
    async def outcome(self, job: JobRecord) -> Success | Defer | None:
        """None when this `build.verify` job is the one to judge its item; otherwise what
        it should do instead of judging."""
        ...

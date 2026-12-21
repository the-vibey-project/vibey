# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class NotificationSinkInterface(Protocol):
    """Best-effort operator notification delivery.

    ``config`` is the project configuration that enabled the sink.  Keeping it
    on the call means a single application process can safely drive several
    projects with different webhook recipients without putting configuration
    policy in the application layer.
    """

    async def notify(
        self,
        *,
        project_id: UUID,
        kind: str,
        title: str,
        message: str,
        payload: Mapping[str, object] | None = ...,
        config: Mapping[str, object] | None = ...,
    ) -> Mapping[str, object]: ...

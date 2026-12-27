# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.notice_reason import NoticeReason
    from vibey.domain.engine.services.interfaces.notifications_config_interface import (
        NotificationsConfigInterface,
    )


@runtime_checkable
class NoticeChannelsInterface(Protocol):
    """Reads a project's configured channels against what a sink reported."""

    def silence(self, config: NotificationsConfigInterface) -> NoticeReason | None: ...

    def undelivered(
        self, result: Mapping[str, object], config: NotificationsConfigInterface
    ) -> str | None: ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GateNotice` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.event_kind import EventKind
    from vibey.domain.engine.services.interfaces.notice_channels_interface import (
        NoticeChannelsInterface,
    )


@runtime_checkable
class GateNoticeInterface(Protocol):
    @property
    def delivered(self) -> bool: ...

    @property
    def event_kind(self) -> EventKind: ...

    def payload(self) -> dict[str, object]: ...

    @classmethod
    def notice_channels(cls) -> NoticeChannelsInterface: ...

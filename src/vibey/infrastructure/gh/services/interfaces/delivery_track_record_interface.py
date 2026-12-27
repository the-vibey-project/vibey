# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.track_record import TrackRecord


@runtime_checkable
class DeliveryTrackRecordInterface(Protocol):
    @property
    def time(self) -> TrackRecord: ...

    @property
    def dollars(self) -> TrackRecord: ...

    @property
    def dimensions(self) -> Mapping[str, TrackRecord]: ...

    def as_dict(self) -> dict[str, object]: ...

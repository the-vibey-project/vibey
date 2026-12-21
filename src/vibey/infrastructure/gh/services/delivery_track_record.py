# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.track_record import TrackRecord
from vibey.infrastructure.gh.services.interfaces.delivery_track_record_interface import (
    DeliveryTrackRecordInterface,
)

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class DeliveryTrackRecord(DeliveryTrackRecordInterface):
    time: TrackRecord
    dollars: TrackRecord
    dimension_records: tuple[tuple[str, TrackRecord], ...] = ()

    @property
    def dimensions(self) -> Mapping[str, TrackRecord]:
        return dict(self.dimension_records)

    @staticmethod
    def _record_dict(record: TrackRecord) -> dict[str, object]:
        return {
            "graded": record.graded,
            "ungraded": record.ungraded,
            "mean_error": record.mean_error,
            "mean_abs_error": record.mean_abs_error,
        }

    def as_dict(self) -> dict[str, object]:
        return {
            "time": self._record_dict(self.time),
            "dollars": self._record_dict(self.dollars),
            "dimensions": {
                name: self._record_dict(record) for name, record in self.dimension_records
            },
        }

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName


@dataclass(frozen=True, slots=True)
class SurfaceRequest:
    """One operation asked of a surface lane."""

    request_id: str
    op_id: str
    surface: SurfaceName
    operation: str
    args: Mapping[str, object]
    requested_at: datetime
    start_by: datetime
    caller: SurfaceCaller
    grant: bool = False

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        SurfaceProtocol._require_id("request_id", self.request_id)
        SurfaceProtocol._require_id("op_id", self.op_id)
        SurfaceProtocol._require_aware("requested_at", self.requested_at)
        SurfaceProtocol._require_aware("start_by", self.start_by)
        if self.start_by < self.requested_at:
            raise ValueError("start_by must not be before requested_at")

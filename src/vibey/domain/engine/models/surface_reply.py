# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.reply_status import ReplyStatus


@dataclass(frozen=True, slots=True)
class SurfaceReply:
    """A lane's answer to one request."""

    request_id: str
    op_id: str
    status: ReplyStatus
    result: object
    detail: str
    replayed: bool
    instance: str
    finished_at: datetime

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        SurfaceProtocol._require_detail(self.detail)
        SurfaceProtocol._require_aware("finished_at", self.finished_at)
        if not self.instance:
            raise ValueError("instance must not be empty")

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from vibey.domain.engine.models.session_event_kind import SessionEventKind
from vibey.infrastructure.engine.controllers.engine_app import EngineApp


class AcpSessionEventBody(BaseModel):
    """The body of `POST /api/v1/acp/sessions/{session_id}/events`: one event of its log."""

    model_config = ConfigDict(extra="forbid")

    seq: int = Field(
        ge=1, le=EngineApp.MAX_SEQ, description="The event's place in the session's log."
    )
    kind: SessionEventKind = Field(description="What the event records.")
    payload: dict[str, Any] = Field(description="What it records; kept as given.")

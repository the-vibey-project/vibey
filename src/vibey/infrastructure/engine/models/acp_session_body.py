# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field, field_validator

from vibey.domain.engine.models.session_log_support import SessionLogSupport
from vibey.infrastructure.engine.controllers.engine_app import EngineApp


class AcpSessionBody(BaseModel):
    """The body of `POST /api/v1/acp/sessions`: a session `vibey acp` keeps."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(pattern=EngineApp.SESSION_ID_PATTERN, description="The session's UUID.")
    cwd: str = Field(
        min_length=1,
        max_length=SessionLogSupport.MAX_CWD_CHARS,
        pattern=EngineApp.CWD_PATTERN,
        description="The absolute folder the session was opened in; printable characters only.",
    )

    @field_validator("cwd")
    @classmethod
    def _printable(cls, value: str) -> str:
        # A folder is shown in every editor's session picker and sent back on a load, so it can
        # be neither escaped nor trusted: one with a control, format or bidi character is refused.
        if not value.isprintable():
            raise ValueError("cwd must hold printable characters only")
        return value

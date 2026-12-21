# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from vibey.domain.engine.services.web_tools import WebTools


class WebFetchBody(BaseModel):
    """The body of `POST /api/v1/web/fetch`: one URL. No method, header, cookie or body: the hub
    sends a fixed GET of its own."""

    model_config = ConfigDict(extra="forbid")

    url: str = Field(
        min_length=1,
        max_length=WebTools.MAX_URL_CHARS,
        description="A public http(s) page. It leaves this computer: never put a secret in it.",
    )
    project_id: UUID | None = Field(
        default=None,
        description="Also record this fetch on this project's ledger; the latest project's always has it.",
    )

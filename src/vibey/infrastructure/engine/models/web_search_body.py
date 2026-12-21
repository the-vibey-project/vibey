# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from vibey.domain.engine.services.web_tools import WebTools


class WebSearchBody(BaseModel):
    """The body of `POST /api/v1/web/search`: the query, and nothing the caller could use to
    send anything else (no header, no backend, no URL)."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        min_length=1,
        max_length=WebTools.MAX_QUERY_CHARS,
        description="What to search the web for. It leaves this computer: never put a secret in it.",
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        le=WebTools.MAX_SEARCH_LIMIT,
        description="The most results to return; the hub's VIBEY_SEARCH_RESULTS when left out.",
    )
    project_id: UUID | None = Field(
        default=None,
        description="Also record this search on this project's ledger; the latest project's always has it.",
    )

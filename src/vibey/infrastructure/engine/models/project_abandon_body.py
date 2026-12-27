# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field


class ProjectAbandonBody(BaseModel):
    """The body of `POST /api/v1/projects/{project_id}/abandon`."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(description="Why; recorded on the project's ledger with the move.")
    dry_run: bool = Field(default=False, description="List what would be cancelled; write nothing.")

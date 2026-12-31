# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field


class ProjectBuildBody(BaseModel):
    """The body of `POST /api/v1/projects/{project_id}/build`: how to skip DESIGN."""

    model_config = ConfigDict(extra="forbid")

    check: list[str] = Field(default_factory=list, description="Commands that prove the work.")
    plan: dict[str, object] | None = Field(
        default=None, description="Your own work plan; without it the intake and answers are built."
    )

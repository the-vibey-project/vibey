# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field


class ProjectStartBody(BaseModel):
    """The body of `POST /api/v1/projects`: a name and what to build, and never a path."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="The project's name; it becomes a folder name on the host.")
    intake: str = Field(default="", description="What the person wants built, in their own words.")
    build: bool = Field(
        default=False, description="Skip DESIGN and build the intake as one item (ADR-0145)."
    )
    check: list[str] = Field(
        default_factory=list, description="With build: commands that prove the work."
    )
    plan: dict[str, object] | None = Field(
        default=None, description="Your own work plan, built without DESIGN."
    )
    no_deploy: bool = Field(
        default=False,
        description="Finish locally after REVIEW without asking about deployment.",
    )

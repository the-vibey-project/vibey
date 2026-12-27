# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field

from vibey.infrastructure.engine.controllers.engine_app import EngineApp


class InputBody(BaseModel):
    """The body of `POST /api/v1/projects/{project_id}/inputs`: one pasted text and its name."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        default="paste",
        min_length=1,
        max_length=255,
        description="What a run sees it as: one path segment, `paste` when left out.",
    )
    text: str = Field(
        min_length=1,
        max_length=EngineApp.INPUT_TEXT_MAX_CHARS,
        description="The text every BUILD run of the project is given.",
    )

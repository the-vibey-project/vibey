# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GateAnswerBody(BaseModel):
    """The body of `POST /api/v1/gates/{gate_id}/answer`."""

    model_config = ConfigDict(extra="forbid")

    answer: dict[str, Any] = Field(
        description='The answer, as `vibey answer --raw` takes it, e.g. {"choice": "yes"}.'
    )
    request_id: str | None = Field(
        default=None,
        description="Names this request so a retry of the same answer is a no-op.",
    )

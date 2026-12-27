# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatMessageBody(BaseModel):
    """The body of `POST /api/v1/chat/messages`: a chat turn or `/` command."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        description="A `/` command (e.g. `/status`, `/gates`, `/new demo build a cli`) or a question."
    )
    project_id: UUID | None = Field(
        default=None,
        description="The active project UUID in the chat session, if one is selected.",
    )
    request_id: str | None = Field(
        default=None,
        description="Optional idempotency key when answering a gate from chat.",
    )

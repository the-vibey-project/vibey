# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field

from vibey.domain.engine.models.hub_scope import HubScope


class OfferBody(BaseModel):
    """The body of `POST /api/v1/pairing/offers` (the host only)."""

    model_config = ConfigDict(extra="forbid")

    scopes: list[HubScope] = Field(
        min_length=1, description="What a device claiming the code may do; never empty."
    )

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, ConfigDict, Field

from vibey.domain.engine.services.hub_pairing_support import HubPairingSupport


class ClaimBody(BaseModel):
    """The body of `POST /api/v1/pairing/claim` (a device, before it holds a key)."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        min_length=HubPairingSupport.CODE_DIGITS,
        max_length=HubPairingSupport.CODE_DIGITS,
        description="The code the host shows.",
    )
    name: str = Field(min_length=1, max_length=64, description="What the device calls itself.")

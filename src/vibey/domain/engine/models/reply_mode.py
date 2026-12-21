# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class ReplyMode(StrEnum):
    """How a lane answers a request."""

    ANSWER = "answer"
    """It sends back the result."""
    ACK = "ack"
    """It sends back that the call finished, with no value."""
    ACCEPT = "accept"
    """It sends back that the request was taken; the effect happens after."""

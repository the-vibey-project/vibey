# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class NoticeReason(StrEnum):
    """Why a notice reached nobody."""

    DISABLED = "disabled"
    """`[notifications] enabled` is false -- the default."""
    NO_CHANNEL = "no_channel"
    """Enabled, but with no webhook, messaging, email or SMS channel: there is nowhere to send it."""
    CONFIG_INVALID = "config_invalid"
    """The project's `[notifications]` table does not parse, so no channel can be trusted."""
    UNWIRED = "unwired"
    """This process was composed without a notification sink."""
    FAILED = "failed"
    """A channel was tried and did not deliver."""

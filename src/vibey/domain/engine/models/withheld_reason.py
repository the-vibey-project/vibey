# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class WithheldReason(StrEnum):
    """Why an event was withheld whole. Checked in this order; the first wins."""

    UNTRUSTED_PROVENANCE = "untrusted_provenance"
    ENGINE_CHATTER = "engine_chatter"
    KIND_NOT_ALLOWLISTED = "kind_not_allowlisted"

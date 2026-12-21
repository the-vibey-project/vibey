# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class MalformedRunMessage(VibeyError):
    """A run-protocol message that is not one (ADR-0046 §3): an unknown schema, a missing or
    unknown key -- every capacity or completion key among them -- a wrong type, or a time with
    no zone. The message names the key at fault. An exception type, so it has no interface
    beside it: a `Protocol` cannot be raised or caught."""

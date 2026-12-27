# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.redaction import Redaction


@dataclass(frozen=True, slots=True)
class RedactedArgs:
    """Arguments after redaction, with the list of what was redacted."""

    args: Mapping[str, object]
    redactions: tuple[Redaction, ...]

    @property
    def retained(self) -> bool:
        """Whether the request can be rebuilt from this record: nothing was redacted."""
        return not self.redactions

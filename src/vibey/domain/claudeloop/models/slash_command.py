# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.services.parsed_slash import ParsedSlash


@dataclass(frozen=True, slots=True)
class SlashCommand:
    """Inject a validated slash command as the next prompt."""

    text: str

    def __post_init__(self) -> None:
        ParsedSlash.parse_slash(self.text)

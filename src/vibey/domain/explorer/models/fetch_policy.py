# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""How the explorer is allowed to fetch. Every value is declared by the caller (12.c)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FetchPolicy:
    """The identity and limits of one fetcher. There are no defaults."""

    user_agent: str
    requests_per_minute: float
    burst: int
    timeout_seconds: float
    max_bytes: int

    def __post_init__(self) -> None:
        if not self.user_agent.strip() or not self.user_agent.isprintable():
            raise ValueError("fetch policy user_agent must identify the fetcher")
        if not self.requests_per_minute > 0:
            raise ValueError("fetch policy requests_per_minute must be positive")
        if self.burst < 1:
            raise ValueError("fetch policy burst must be at least 1")
        if not self.timeout_seconds > 0:
            raise ValueError("fetch policy timeout_seconds must be positive")
        if self.max_bytes < 1:
            raise ValueError("fetch policy max_bytes must be at least 1")

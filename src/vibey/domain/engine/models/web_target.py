# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WebTarget:
    """One URL the hub may fetch, read apart: never its user name, password or fragment."""

    scheme: str
    host: str
    """Lowercase ASCII (IDNA), without a trailing dot; an IPv6 address without brackets."""
    port: int
    target: str
    """The request target: the path (at least `/`) and, when there is one, `?` and the query."""

    @property
    def netloc(self) -> str:
        from vibey.domain.engine.services.web_tools import WebTools

        host = f"[{self.host}]" if ":" in self.host else self.host
        default = WebTools._DEFAULT_PORTS[self.scheme]
        return host if self.port == default else f"{host}:{self.port}"

    @property
    def url(self) -> str:
        return f"{self.scheme}://{self.netloc}{self.target}"

    @property
    def shown(self) -> str:
        """The URL as it may be logged or shown: without its query."""
        return f"{self.scheme}://{self.netloc}{self.target.split('?', 1)[0]}"

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from dataclasses import dataclass, field

from vibey.domain.engine.services.web_tools import WebTools


@dataclass(frozen=True, slots=True)
class WebToolSettings:
    """`[web]`: the budgets, the hosts and the bounds of the hub's web tools (ADR-0018)."""

    searches_per_hour: int = WebTools.DEFAULT_SEARCHES_PER_HOUR
    fetches_per_hour: int = WebTools.DEFAULT_FETCHES_PER_HOUR
    session_searches: int = WebTools.DEFAULT_SESSION_SEARCHES
    """How many searches one engine session may make in all, for as long as it runs (SP-LOOPS
    Phase 6, R2): a cap per session, not per hour. Each also draws on the agent's
    `searches_per_hour`."""
    session_fetches: int = WebTools.DEFAULT_SESSION_FETCHES
    """The same for fetches; each also draws on the agent's `fetches_per_hour`."""
    allow_hosts: tuple[str, ...] | None = None
    """None: any public host. A list, even an empty one: only those hosts and their subdomains."""
    deny_hosts: tuple[str, ...] = ()
    max_bytes: int = WebTools.DEFAULT_MAX_BYTES
    max_chars: int = WebTools.DEFAULT_MAX_CHARS
    timeout_seconds: float = WebTools.DEFAULT_TIMEOUT_SECONDS
    max_redirects: int = WebTools.DEFAULT_MAX_REDIRECTS
    content_types: tuple[str, ...] = field(default=WebTools.DEFAULT_CONTENT_TYPES)

    def __post_init__(self) -> None:
        for name, (low, high) in WebTools._BOUNDS.items():
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"[web] {name} must be a whole number from {low:g} to {high:g}")
        timeout = self.timeout_seconds
        if isinstance(timeout, bool) or not isinstance(timeout, int | float):
            raise ValueError("[web] timeout_seconds must be a number of seconds")
        if not math.isfinite(timeout) or not 0 < timeout <= 600:
            raise ValueError("[web] timeout_seconds must be above 0 and at most 600")
        for kind in self.content_types:
            if not WebTools._CONTENT_TYPE.match(kind):
                raise ValueError(
                    f"[web] content_types: {kind!r} is not a lowercase type/subtype (no wildcard)"
                )
        object.__setattr__(self, "content_types", tuple(dict.fromkeys(self.content_types)))
        object.__setattr__(
            self,
            "deny_hosts",
            tuple(dict.fromkeys(WebTools._clean_host(h, "deny_hosts") for h in self.deny_hosts)),
        )
        if self.allow_hosts is not None:
            object.__setattr__(
                self,
                "allow_hosts",
                tuple(
                    dict.fromkeys(WebTools._clean_host(h, "allow_hosts") for h in self.allow_hosts)
                ),
            )

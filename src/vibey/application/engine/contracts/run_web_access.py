# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path

from vibey.application.engine.contracts.session_grant import SessionGrant
from vibey.domain.engine.models.session_web_state import WebState


@dataclass(frozen=True, slots=True)
class RunWebAccess:
    """Whether one engine run can reach the web, as the worker decided when it started (SP-LOOPS
    Phase 6, Task 5).

    ``hub``: the session holds ``grant``, its own web-only principal, and reaches the hub at
    ``hub_url`` (loopback, no path); its environment names the URL and ``grant.token_file``,
    never the token. ``none``: the session has no web, and ``reason`` (one of the fixed reasons
    in `domain/session_web_state.py`) says why. Anything else is refused when it is built."""

    state: WebState
    hub_url: str = ""
    grant: SessionGrant | None = None
    reason: str = ""

    def __post_init__(self) -> None:
        if self.state == "hub":
            if not self.hub_url or self.grant is None or self.reason:
                raise ValueError("web access through the hub needs its URL and grant, no reason")
        elif self.state == "none":
            if self.hub_url or self.grant is not None or not self.reason:
                raise ValueError("no web access needs a reason, and no URL or grant")
        else:
            raise ValueError(f"unknown web state {self.state!r}")

    @property
    def token_file(self) -> Path | None:
        """Where the session's token is, or None when it has none."""
        return None if self.grant is None else self.grant.token_file

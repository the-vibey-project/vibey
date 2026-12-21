# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of `web/guarded_opener.py` (ADR-0016). Interfaces declare; they never consume."""

from __future__ import annotations

import urllib.request
from http.client import HTTPMessage
from typing import IO, Protocol, runtime_checkable


@runtime_checkable
class SameOriginRedirectsInterface(Protocol):
    """A `urllib` redirect handler that follows a redirect only within its own origin."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        """The follow-up request, or None (the redirect is then raised as its HTTPError)."""
        ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redirects are refused to `urllib`, so the fetcher judges each target before requesting it."""

from __future__ import annotations

import urllib.request
from typing import IO, TYPE_CHECKING

from vibey.infrastructure.explorer.services.interfaces.redirect_refusal_interface import (
    RedirectRefusalInterface,
)

if TYPE_CHECKING:
    from http.client import HTTPMessage


class RedirectRefusal(urllib.request.HTTPRedirectHandler, RedirectRefusalInterface):
    """A 3xx then raises `HTTPError` carrying its `Location`."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        return None

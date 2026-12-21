# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import urllib.parse
import urllib.request
from http.client import HTTPMessage
from typing import IO

from vibey.infrastructure.engine.services.interfaces.same_origin_redirects_interface import (
    SameOriginRedirectsInterface,
)


class SameOriginRedirects(urllib.request.HTTPRedirectHandler, SameOriginRedirectsInterface):
    """Follows a redirect only within the origin it started from.

    Declared by `interfaces/guarded_opener_interface.py::SameOriginRedirectsInterface`."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        here = urllib.parse.urlsplit(req.full_url)
        there = urllib.parse.urlsplit(urllib.parse.urljoin(req.full_url, newurl))
        if (here.scheme, here.netloc) != (there.scheme, there.netloc):
            # None makes urllib raise the redirect as the HTTPError it was.
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)

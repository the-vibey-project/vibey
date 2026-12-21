# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import http.client
import re
from collections.abc import Callable
from typing import Final

from vibey.infrastructure.engine.services.interfaces.fetch_interface import FetchInterface
from vibey.infrastructure.engine.services.webhook_publisher import WebhookPublisher


class Fetch(FetchInterface):
    """The pieces a page fetch is made of: the pinned connection, HTML to text, and the page a
    caller is handed.

    The fetch itself is the hub's guarded one (`guarded_fetch.py`), and `vibey fetch` and the
    DESIGN stage's research reach it through `page_fetcher.py` (SP-ACP Task 11a): this module keeps
    only what both share. What a fetch returns is untrusted data, and the caller says so; its title
    and text carry no terminal escape sequence or control character (`untrusted_text.py`).
    """

    USER_AGENT: Final = "vibey-research/1.0 (+https://github.com/the-vibey-project/vibey)"

    _SKIPPED: Final = frozenset(
        {
            "script",
            "style",
            "noscript",
            "nav",
            "header",
            "footer",
            "aside",
            "form",
            "svg",
            "template",
        }
    )

    _BLOCKS: Final = frozenset(
        {
            "p",
            "div",
            "br",
            "li",
            "ul",
            "ol",
            "tr",
            "table",
            "section",
            "article",
            "pre",
            "blockquote",
        }
        | {f"h{n}" for n in range(1, 7)}
    )

    _BLANKS = re.compile(r"[ \t\f\v]+")

    _LINES = re.compile(r"\n\s*\n+")

    Connect = Callable[[str, str, int, str, float], http.client.HTTPConnection]

    @staticmethod
    def pinned_connect(
        scheme: str, host: str, port: int, ip: str, timeout: float
    ) -> http.client.HTTPConnection:
        """A connection to `ip` that still names `host` for the Host header and TLS. An https
        connection verifies the certificate against `host` with Python's default context."""
        if scheme == "https":
            return WebhookPublisher._pinned_connection_class(http.client.HTTPSConnection, ip)(
                host, port, timeout=timeout
            )
        return WebhookPublisher._pinned_connection_class(http.client.HTTPConnection, ip)(
            host, port, timeout=timeout
        )

    @staticmethod
    def html_to_text(markup: str) -> tuple[str, str]:
        """`(title, text)` of an HTML document: no scripts, styles or navigation."""
        from vibey.infrastructure.engine.services._text_extractor import _TextExtractor

        extractor = _TextExtractor()
        extractor.feed(markup)
        extractor.close()
        return " ".join(extractor.title.split()), extractor.text()

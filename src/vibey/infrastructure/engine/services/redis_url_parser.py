# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Read a redis:// cache URL."""

from __future__ import annotations

import urllib.parse

from vibey.infrastructure.engine.models.redis_url import RedisUrl
from vibey.infrastructure.engine.services.interfaces.redis_url_parser_interface import (
    RedisUrlParserInterface,
)


class RedisUrlParser(RedisUrlParserInterface):
    def parse(self, url: str) -> RedisUrl:
        parts = urllib.parse.urlsplit(url.strip())
        if parts.scheme != "redis" or not parts.hostname:
            raise ValueError(f"cache url must be a redis:// URL with a host, got {url!r}")
        return RedisUrl(
            host=parts.hostname,
            port=parts.port or 6379,
            password=urllib.parse.unquote(parts.password) if parts.password else None,
            db=int(parts.path.lstrip("/") or 0) if parts.path else 0,
        )

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a cache server is, as a redis:// URL names it."""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RedisUrl:
    host: str
    port: int
    password: str | None
    db: int

    @classmethod
    def parse(cls, url: str) -> RedisUrl:
        parts = urllib.parse.urlsplit(url.strip())
        if parts.scheme != "redis" or not parts.hostname:
            raise ValueError(f"cache url must be a redis:// URL with a host, got {url!r}")
        return cls(
            host=parts.hostname,
            port=parts.port or 6379,
            password=urllib.parse.unquote(parts.password) if parts.password else None,
            db=int(parts.path.lstrip("/") or 0) if parts.path else 0,
        )

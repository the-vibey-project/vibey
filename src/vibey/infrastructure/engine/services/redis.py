# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.engine.services.interfaces.redis_interface import RedisInterface


class Redis(RedisInterface):
    """Redis Cache adapter implementing the Cache port (ADR-0042).

    Self-hosted Redis over a minimal stdlib-socket RESP client: GET, SET with an
    optional EX expiry, DEL, plus AUTH and SELECT when the URL carries them. No
    third-party client -- the port's surface is four commands, and a socket plus
    twenty lines of RESP is the whole protocol those commands need.
    """

    @staticmethod
    def _encode(*parts: bytes) -> bytes:
        return b"*%d\r\n" % len(parts) + b"".join(b"$%d\r\n%s\r\n" % (len(p), p) for p in parts)

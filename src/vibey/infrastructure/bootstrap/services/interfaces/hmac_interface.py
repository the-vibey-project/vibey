# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Hmac` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class HmacInterface(Protocol):
    @staticmethod
    def verify_hmac_signature(
        secret: str, raw_body: bytes, header_value: str, *, prefix: str = ...
    ) -> bool:
        """Constant-time HMAC-SHA256 verify (GitHub/Sumo ``sha256=…`` style)."""
        ...

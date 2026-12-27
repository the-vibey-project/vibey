# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Security` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SecurityInterface(Protocol):
    @staticmethod
    def compare_secrets(a: str | bytes | None, b: str | bytes | None) -> bool:
        """Constant-time equality. Returns False on any None / empty input."""
        ...

    @staticmethod
    async def verify_api_key_header(
        x_api_key: str | None, *, env_var: str = ..., fail_open_when_unset: bool = ...
    ) -> None:
        """FastAPI dependency. Raises ``HTTPException(401)`` on mismatch."""
        ...

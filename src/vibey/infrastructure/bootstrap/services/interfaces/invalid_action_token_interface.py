# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InvalidActionToken` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class InvalidActionTokenInterface(Protocol):
    @staticmethod
    def issue_action_token(
        secret: str, *, action: str, ttl_seconds: int = ..., payload: dict[str, Any] | None = ...
    ) -> str: ...

    @staticmethod
    def verify_action_token(secret: str, token: str, *, expected_action: str) -> dict[str, Any]: ...

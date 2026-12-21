# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Permission` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PermissionInterface(Protocol):
    @staticmethod
    def parse_user_permission_mode(value: str) -> Any: ...

    @staticmethod
    def to_sdk_permission_mode(mode: Any) -> Any: ...

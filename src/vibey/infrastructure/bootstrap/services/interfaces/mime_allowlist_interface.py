# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MimeAllowlist` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class MimeAllowlistInterface(Protocol):
    @property
    def allowed(self) -> frozenset[str]: ...

    def allows(self, content_type: str | None) -> bool: ...

    def reject_reason(self, content_type: str | None) -> str | None: ...

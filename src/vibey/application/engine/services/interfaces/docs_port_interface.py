# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The Documentation port seam (ADR-0042)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DocsPortInterface(Protocol):
    """Common protocol for documentation platforms."""

    async def create_page(
        self, title: str, content: str, *, idempotency_key: str | None = None
    ) -> str:
        """Create a documentation page and return its page identifier.

        The key identifies one logical create. The backend may not deduplicate it; the surface
        lane guards it (ADR-0047 §8).
        """
        ...

    async def update_page(self, page_id: str, content: str) -> None:
        """Update the content of an existing documentation page."""
        ...

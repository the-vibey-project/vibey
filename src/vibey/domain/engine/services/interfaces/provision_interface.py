# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Provision` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.provision_spec import ProvisionSpec


@runtime_checkable
class ProvisionInterface(Protocol):
    @staticmethod
    def render_block(spec: ProvisionSpec) -> str: ...

    @staticmethod
    def merge_router(existing: str | None, block: str) -> str:
        """Preserves any hand-written content outside vibey's markers; replaces only vibey's own block, or appends it to unmarked existing content."""
        ...

    @staticmethod
    def content_digest(content: str) -> str: ...

    @staticmethod
    def needs_write(existing: str | None, rendered: str) -> bool:
        """The idempotence check: true only when writing would actually change the file, so a job that finds correct digests already present writes nothing (ADR-0011)."""
        ...

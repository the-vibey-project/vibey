# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalTokenStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.serving_record import ServingRecord


@runtime_checkable
class LocalTokenStoreInterface(Protocol):
    def token(self) -> str:
        """The token, created (0600) on first call. The file is opened without following a symlink and checked on the open descriptor: owned by this account and readable by no other, or it is refused rather than trusted -- whoever could plant it would know the host's key (security review of #1155)."""
        ...

    def agent_token(self) -> str:
        """The token a host LLM's MCP server presents (ADR-0100): a second key, made the same way as the host's, that the hub honours with the narrower `[hub] agent_scopes`."""
        ...

    def run_key(self) -> bytes:
        """The key the hub mints workflows request ids under, created (0600) on first call with `RUN_KEY_BYTES` random bytes, under the token's checks. A file of any other length is refused (`ValueError`): a truncated key is not a weaker key to carry on with."""
        ...

    def record_serving(self, record: ServingRecord) -> None:
        """Writes the runtime record, replacing any earlier one. The staged file is made exclusively, owner-only, never through a symlink."""
        ...

    def clear_serving(self, pid: int | None = ...) -> None:
        """Removes the runtime record -- only when it names `pid`, if one is given, so a hub that failed to start never erases the record of one that is running."""
        ...

    def serving(self) -> ServingRecord | None:
        """The runtime record, or `None` when there is none. A malformed record raises `ValueError`: it is not the same fact as no record."""
        ...

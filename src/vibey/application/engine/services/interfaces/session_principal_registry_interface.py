# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class SessionPrincipalRegistryInterface(Protocol):
    """The session principals the worker minted, by their token's SHA-256 digest, where the
    hub -- another process on the same host -- finds them. It holds digests, never tokens."""

    def record(self, digest: str, principal: Any) -> None:
        """Registers `principal` under `digest` (64 lower-case hex characters, or
        `ValueError`)."""
        ...

    def find(self, digest: str) -> Any | None:
        """The principal registered under `digest`, or `None` when there is none (a name that
        is not a digest is none). Raises `PermissionError` for an entry or folder that is not
        this account's own, owner-only and real, and `ValueError` for a malformed entry."""
        ...

    def forget(self, digest: str) -> bool:
        """Removes the entry under `digest` and says whether there was one. Never follows a
        symlink."""
        ...

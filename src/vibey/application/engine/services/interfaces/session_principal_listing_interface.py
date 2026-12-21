# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams over sessions that ended without being revoked (SP-LOOPS Phase 6, Task 7; R4).

A worker that crashed or was killed never revokes its sessions: their registry entries stay until
their expiry, refused by the hub from then on, and are the start-up sweep's to remove.
`SessionPrincipalListingInterface` is what the sweep and the hub's web budget consume, and the
registry implements (`infrastructure/hub/session_registry.py`); `SessionRegistrySweepInterface` is
what a worker runs once as it starts (`session_registry_sweep.py`). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.session_registry_listing import SessionRegistryListing


@runtime_checkable
class SessionPrincipalListingInterface(Protocol):
    """Every session principal the registry holds, and removal by digest."""

    def entries(self) -> SessionRegistryListing:
        """Every entry, read afresh, in name order. An entry that cannot be read -- malformed,
        not this account's own and owner-only, a symlink, not a file -- is named in
        `unreadable` and never listed; a name that is not `<digest>.json` (a staged write) is
        not an entry. A registry never made lists nothing. Raises `PermissionError` when the
        registry's folder itself is not this account's own and owner-only, or is a symlink: then
        nothing in it can be trusted."""
        ...

    def forget(self, digest: str) -> bool:
        """Removes the entry under `digest` and says whether there was one. Never follows a
        symlink."""
        ...

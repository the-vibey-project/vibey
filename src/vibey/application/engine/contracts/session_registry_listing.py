# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.session_registry_entry import SessionRegistryEntry


@dataclass(frozen=True, slots=True)
class SessionRegistryListing:
    """Every session principal the registry holds, and every entry it could not read.

    `unreadable` names each by its path and why (malformed, not this account's own and
    owner-only, a symlink, not a file): such an entry is never trusted, so its principal is not
    listed, and never removed, since what it is cannot be known."""

    entries: tuple[SessionRegistryEntry, ...]
    unreadable: tuple[str, ...]

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ConsentGuardInterface(Protocol):
    def require(self, consent: Any, expected_digest: str) -> None:
        """Raises `MutationNotAuthorizedError` unless the consent authorizes mutating the
        scope that hashes to `expected_digest`."""
        ...

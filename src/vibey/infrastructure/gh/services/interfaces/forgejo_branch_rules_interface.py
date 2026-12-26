# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ForgejoBranchRules` offers: a ruleset document mapped onto Forgejo and back."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ForgejoBranchRulesInterface(Protocol):
    def protection(self, document: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        """The Forgejo branch protection saying `document`, or every item it cannot express."""
        ...

    def waivers(self, document: dict[str, Any]) -> tuple[str, ...]:
        """One line, with its reason, for each rule of `document` the profile waives."""
        ...

    def branch(self, document: dict[str, Any]) -> str:
        """The one branch `document` governs, or `""`."""
        ...

    def document(self, protection: dict[str, Any], name: str, branch: str) -> dict[str, Any]:
        """A Forgejo branch protection as the ruleset document it amounts to."""
        ...

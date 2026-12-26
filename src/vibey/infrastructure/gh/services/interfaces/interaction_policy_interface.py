# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one contract every chat surface asks before it answers; interfaces declare, never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class InteractionPolicyInterface(Protocol):
    """Loop guard, trust, stranger opt-in, budget, and text-is-data."""

    def is_own(self, author: str) -> bool:
        """Whether `author` is the automation itself, which must never be answered."""
        ...

    def is_trusted(self, author: str) -> bool:
        """Whether `author` is in the trusted set."""
        ...

    def may_respond(self, author: str) -> bool:
        """Whether `author` gets an answer at all: trusted, or strangers are opted in."""
        ...

    def within_budget(self, interactions: int) -> bool:
        """Whether a thread that has used `interactions` may have one more."""
        ...

    def as_data(self, text: str, *, limit: int = ...) -> str:
        """Untrusted or outbound text as one bounded, inert line."""
        ...

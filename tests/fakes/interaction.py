# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An in-memory interaction policy (#1510): literal actor sets, and a record of every question."""

from __future__ import annotations


class InMemoryInteractionPolicy:
    """Answers from literal sets and records each question, so a consumer test can prove it asked."""

    def __init__(
        self,
        *,
        own: frozenset[str] = frozenset(),
        trusted: frozenset[str] = frozenset(),
        respond_to_untrusted: bool = False,
        budget: int = 10,
    ) -> None:
        self.own = own
        self.trusted = trusted
        self.respond_to_untrusted = respond_to_untrusted
        self.budget = budget
        self.asked: list[tuple[str, str]] = []

    def is_own(self, author: str) -> bool:
        self.asked.append(("is_own", author))
        return author in self.own

    def is_trusted(self, author: str) -> bool:
        self.asked.append(("is_trusted", author))
        return author in self.trusted

    def may_respond(self, author: str) -> bool:
        self.asked.append(("may_respond", author))
        return author in self.trusted or self.respond_to_untrusted

    def within_budget(self, interactions: int) -> bool:
        self.asked.append(("within_budget", str(interactions)))
        return interactions < self.budget

    def as_data(self, text: str, *, limit: int = 300) -> str:
        self.asked.append(("as_data", text))
        return f"data:{text}"[:limit]

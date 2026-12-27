# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.announcement import Announcement


@runtime_checkable
class AnnouncerInterface(Protocol):
    """Decides what a deploy announces, and announces it without ever failing the deploy."""

    def compose(self, request: Any) -> Announcement:
        """The message for `request`, read from the history and the repository."""
        ...

    def run(
        self, request: Any, webhook_url: str, *, dry_run: bool = ..., github_output: str = ...
    ) -> int:
        """Post the announcement; the exit status, which is 0 whatever the webhook did.

        With no webhook it says so and passes; a webhook failure is a `::warning::`; the URL
        is printed nowhere; a commit already announced for its branch is not posted again.
        With `github_output`, `posted=true|false` and `position=known|unknown|reanchored`
        are appended to that file: the workflow's marker step records this run only when it
        posted and the position is not `unknown`.
        """
        ...

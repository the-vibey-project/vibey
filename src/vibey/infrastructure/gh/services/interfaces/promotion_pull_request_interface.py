# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.promotion_interface import PromotionInterface


@runtime_checkable
class PromotionPullRequestInterface(Protocol):
    """Renders, reads back, and refreshes the title and body of a promotion pull request."""

    def title(self, version: str) -> str:
        """The title for a promotion of `version` — the one spelling create and edit share."""
        ...

    def body(self, result: PromotionInterface) -> str:
        """The body for `result`, opening with a machine-readable record of its version.

        It says whether merging publishes anything, and it says so from the versions on
        both branches rather than as a caveat printed on every promotion. When the pull
        request was opened at a different version than it now carries, it says that too:
        the earlier number is how long the promotion has been open.
        """
        ...

    def recorded_version(self, title: str, body: str) -> str | None:
        """The version this pull request was opened at, or `None` when nothing states it.

        The body's own record comes first; a title in the `chore(release): <version>`
        form is the fallback, because a promotion opened before the record existed never
        had its title changed. Anything else is unknown, never guessed.
        """
        ...

    def read(self, number: int) -> tuple[str, str]:
        """`(title, body)` as the forge holds them now. Raises `RuntimeError` if unreadable."""
        ...

    def write(self, number: int, title: str, body: str) -> None:
        """Replace the title and body of `number`. Raises `RuntimeError` if it cannot."""
        ...

    def refresh(self, number: int, result: PromotionInterface) -> None:
        """Bring an open pull request's title and body up to `result`, noting the outcome.

        Records the version it was opened at on `result`. Sends nothing when the words
        are already current, and never raises: a pull request whose words could not be
        refreshed is still the promotion, so the failure is a note on `result`.
        """
        ...

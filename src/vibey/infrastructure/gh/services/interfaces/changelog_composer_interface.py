# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.announcement import Announcement
    from vibey.infrastructure.gh.models.change_set import ChangeSet
    from vibey.infrastructure.gh.models.commit_record import CommitRecord
    from vibey.infrastructure.gh.models.release_notes import ReleaseNotes
    from vibey.infrastructure.gh.models.surface import Surface


@runtime_checkable
class ChangelogComposerInterface(Protocol):
    """Turns commits or a release's notes into a short, safe, bounded Discord message."""

    def from_commits(self, commits: Sequence[CommitRecord], unread: int = ...) -> ChangeSet:
        """Every commit classified: breaking, a named group, the other group, or noise.

        Noise is counted, not listed. `unread` is commits the range holds that were never
        read, carried so the message can count them rather than lose them.
        """
        ...

    def from_changelog(self, text: str, version: str) -> ReleaseNotes | None:
        """`version`'s section of a changelog as changes, or `None` when there is none."""
        ...

    def render(
        self,
        header: str,
        changes: ChangeSet,
        *,
        more_url: str = ...,
        more_label: str = ...,
        surfaces: Sequence[Surface] = ...,
    ) -> Announcement:
        """The message: header, grouped lines, what was left out and a link to it, and the
        surface links. Never longer than `[announce] max_message_chars`, by construction,
        and never loses a breaking change without counting it by name."""
        ...

    @staticmethod
    def escape(text: str) -> str:
        """`text` as inert Discord content: no mention, link, markdown or control character
        in it can act. Every commit subject and changelog line passes through this."""
        ...

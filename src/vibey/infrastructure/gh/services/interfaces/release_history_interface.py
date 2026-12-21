# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams of `vibey-gh announce`: the changelog a docs deploy posts (vibey ADR-0016).

Four jobs, four contracts, so each can be tested without the others. Reading where the last
announcement stopped is a question for the forge; turning commits or release notes into a
few lines is pure text; delivering those lines is one HTTP request; and deciding which of
them a deploy says is the announcer's. A test hands the announcer a scripted history and a
recording poster and reads the message it would have sent: no network, no clock.

The records they speak in (`CommitRecord`, `CommitRange`, `Position`, `ChangeSet`,
`ReleaseNotes`, `Surface`, `AnnounceRequest`, `Announcement`) are frozen data from `vibey.infrastructure.gh.models.announce_records`,
imported for typing only: naming the shape a seam speaks in is declaring, not consuming.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.commit_range import CommitRange
    from vibey.infrastructure.gh.models.commit_record import CommitRecord
    from vibey.infrastructure.gh.models.position import Position


@runtime_checkable
class ReleaseHistoryInterface(Protocol):
    """Where the previous announcement stopped, and what was committed since (10.g).

    Every answer is a POSITION in the forge's data, a commit, never a time, together with a
    reason that is empty exactly when the answer is known. "Could not ask" is never
    reported as "nothing there".
    """

    def previous_position(self, branch: str, head: str) -> Position:
        """The release commit the last accepted announcement for `branch` covered.

        When it cannot be established, `Position.sha` is `None` with a sentence saying why,
        and `structural` separates a history that could not be READ (the watermark must not
        move) from one that was read and holds no usable position (re-anchor, and say so).
        """
        ...

    def compare(self, base: str, head: str) -> tuple[CommitRange | None, str]:
        """The commits in `base...head` as the forge compares them, or `None` and why."""
        ...

    def commit(self, sha: str) -> tuple[CommitRecord | None, str]:
        """One commit's full message, or `None` and why."""
        ...

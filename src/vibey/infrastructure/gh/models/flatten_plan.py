# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.review_thread import ReviewThread


@dataclass(frozen=True)
class FlattenPlan:
    """The rewrite as data, decided before anything moves and printable on its own."""

    branch: str
    base: str
    base_sha: str
    old_sha: str
    tree: str
    # Every commit in the range, then the non-merge ones the reused SUBJECT comes from.
    # Reported as two numbers because a merge carries no authorship of its own and a range
    # can be all merges, which is a thing a reader should see rather than infer. Everything
    # else — the co-authors, the footers, the references — is read from the whole range,
    # merge commits included, because a merge's message declares them like any other.
    range_size: int
    commits: tuple[str, ...]
    coauthors: tuple[str, ...]
    message: str
    # The issues and discussions the range's commits reference, which keep timeline entries
    # naming commits the rewrite deletes. Reported, never refused on: nothing can save them.
    references: tuple[str, ...] = ()
    # The open pull request whose threads were read, those threads, and — when the check
    # could not be completed — why. `threads_problem` empty is the ONLY thing that means the
    # check was made and covered everything: a forge that could not be asked, a walk that ran
    # out of cursor, and a branch heading a SECOND open pull request that was not read all
    # fill it in. `pull_request is None` with no problem means there is no open pull request.
    pull_request: int | None = None
    threads: tuple[ReviewThread, ...] = ()
    threads_problem: str = ""

    @property
    def subject(self) -> str:
        return self.message.splitlines()[0]

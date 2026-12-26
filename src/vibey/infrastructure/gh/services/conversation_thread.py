# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any, cast
from urllib.parse import urlparse

from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.conversation_thread_interface import (
    ConversationThreadInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)


class ConversationThread(ConversationThreadInterface):
    """One fetched issue or pull request, and the comments a mention can name on it.

    Built from what `fetch_subject` returns, the `gh issue view` shape. It is the one place
    either question below is answered, so `evaluate`, `context` and the command line cannot
    disagree about what kind of thread they are looking at or which comment a mention is.
    """

    def __init__(self, subject: dict[str, Any], forge: ForgeAdapterInterface | None = None) -> None:
        self._subject = subject
        self._forge = forge

    @property
    def number(self) -> int:
        return int(self._subject["number"])

    @property
    def is_pull_request(self) -> bool:
        """The adapter's `isPullRequest` flag, else read from the thread's own URL.

        The flag is the answer on every forge. The URL rule, `.../pull/N` for a pull request,
        remains for a subject built without it.

        `gh issue view` serves a pull request as readily as an issue and has no field that
        names the difference. `isPullRequest`, which this was once read from, is not one of
        its JSON fields — `gh` rejects it rather than ignoring it — so it was never
        requested, never present, and every thread read as an issue: no trusted request on
        a pull request was ever allowed to change a file. The URL is the field that says.
        """
        flag = self._subject.get("isPullRequest")
        if isinstance(flag, bool):
            return flag
        path = urlparse(str(self._subject.get("url") or "")).path
        segments = [part for part in path.split("/") if part]
        return len(segments) >= 2 and segments[-2] == "pull"

    def comment(self, wanted: str) -> dict[str, Any]:
        """The comment `wanted` names, or the newest one on the thread when it is empty.

        A pull request carries two kinds of comment and `gh issue view` returns only one of
        them. A comment written on a line of the diff is a *review* comment, reachable only
        through the pull request review API, and the workflow hands over the ID of whichever
        kind mentioned the trigger — so an ID the thread does not hold is looked up there.

        An ID that names nothing — not on the thread, not a review comment on this pull
        request — is an error. It never falls back to the newest comment, which would
        answer, and on a pull request act on, a request nobody made in the comment that was
        actually written.
        """
        from vibey.infrastructure.gh.services.conversation import Conversation

        comments = [item for item in self._subject.get("comments") or [] if isinstance(item, dict)]
        if not wanted:
            return comments[-1] if comments else {}
        for item in comments:
            if Conversation.matches_comment(item, wanted):
                return item
        if self.is_pull_request and wanted.isdigit():
            return self._review_comment(wanted)
        raise RuntimeError(
            f"comment {wanted} is not on #{self.number}; "
            "refusing to answer a different comment in its place"
        )

    def _review_comment(self, wanted: str) -> dict[str, Any]:
        """A review comment by number, confirmed to belong to this pull request."""
        forge = ForgeSelector().resolve(self._forge)
        found: dict[str, Any] | None = None
        name, problem = forge.repository_name()
        if not problem:
            found, problem = forge.for_repository(name).review_comment(self.number, wanted)
        if problem:
            raise RuntimeError(
                f"comment {wanted} is neither on #{self.number} nor a review comment on it: "
                f"{problem}"
            )
        # The endpoint is repository-wide, so a review comment from any other pull request
        # resolves too. Answering it here would put one thread's request on another.
        pull = str((found or {}).get("pull_request_url") or "")
        if pull.rstrip("/").rsplit("/", 1)[-1] != str(self.number):
            raise RuntimeError(f"review comment {wanted} is not on pull request #{self.number}")
        return cast(dict[str, Any], found)

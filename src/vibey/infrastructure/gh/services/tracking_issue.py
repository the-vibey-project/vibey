# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One tracking issue per condition, opened, kept current and closed by automation.

A condition that nobody is told about is a condition nobody fixes: develop stayed red for
a day while four pull requests merged over it, and an optional publishing channel with no
credential failed a whole release run instead of saying so somewhere it would be read.
Both want the same thing -- exactly one open issue while the condition holds, closed with
a note when it clears -- and that is what this provides, keyed by a marker in the body.

`vibey-gh tracking-issue raise|resolve` exposes it to workflows that decide the condition
themselves; `vibey.infrastructure.gh.services.branch_health` uses it directly.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.tracking_issue_interface import (
    TrackingIssueInterface,
)


class TrackingIssue(TrackingIssueInterface):
    """Implements `TrackingIssueInterface` over the forge adapter."""

    _MARKER = "vibey-gh:tracking"

    _EVENT_MARKER = "vibey-gh:tracking-event"

    def __init__(self, *, forge: ForgeAdapterInterface | None = None) -> None:
        self._injected = forge

    @property
    def _forge(self) -> ForgeAdapterInterface:
        return self._injected or ForgeSelector().automation()

    @staticmethod
    def marker(key: str) -> str:
        """The hidden line that names an issue's condition."""
        return f"<!-- {TrackingIssue._MARKER}:{key} -->"

    def find(self, key: str) -> int | None:
        marker = self.marker(key)
        issues, problem = self._forge.open_issue_bodies()
        self._check(problem)
        found = [int(issue["number"]) for issue in issues if marker in issue["body"]]
        # The oldest, if a race ever opened two: it is the one people have already seen.
        return min(found) if found else None

    def raise_issue(
        self,
        key: str,
        title: str,
        body: str,
        *,
        event: str = "",
        event_key: str = "",
        labels: Sequence[str] = (),
    ) -> tuple[int, bool]:
        forge = self._forge
        full_body = f"{self.marker(key)}\n{body.strip()}\n"
        number = self.find(key)
        created = number is None
        if number is None:
            opened, problem = forge.create_issue(title, full_body, labels)
            if opened is None:
                raise RuntimeError(problem)
            number = opened
        else:
            self._check(forge.update_issue(number, title, full_body)[1])
        if event and event_key:
            self._comment_once(number, event, event_key)
        return number, created

    def resolve(self, key: str, comment: str) -> int | None:
        number = self.find(key)
        if number is None:
            return None
        forge = self._forge
        self._check(forge.comment_on_issue(number, comment)[1])
        self._check(forge.close_issue(number)[1])
        return number

    # ------------------------------------------------------------------ forge calls

    def _comment_once(self, number: int, text: str, event_key: str) -> None:
        marker = f"<!-- {TrackingIssue._EVENT_MARKER}:{event_key} -->"
        forge = self._forge
        bodies, problem = forge.issue_comment_bodies(number)
        self._check(problem)
        if any(marker in body for body in bodies):
            return
        self._check(forge.comment_on_issue(number, f"{marker}\n{text.strip()}\n")[1])

    @staticmethod
    def _check(problem: str) -> None:
        if problem:
            raise RuntimeError(problem)

    # ------------------------------------------------------------------ the command

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        actions = parser.add_subparsers(dest="tracking_action", required=True)
        raise_ = actions.add_parser("raise", help="open or update the issue for a condition")
        raise_.add_argument("--key", required=True, help="the condition's stable identifier")
        raise_.add_argument("--title", required=True)
        raise_.add_argument("--body", required=True, help="the issue body, kept current")
        raise_.add_argument("--event", default="", help="a comment added once per --event-key")
        raise_.add_argument("--event-key", default="")
        raise_.add_argument("--label", action="append", default=[], help="an existing label")
        resolve = actions.add_parser("resolve", help="comment on and close the issue, if open")
        resolve.add_argument("--key", required=True)
        resolve.add_argument("--comment", required=True)
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        tracker = cls()
        try:
            if args.tracking_action == "raise":
                number, created = tracker.raise_issue(
                    args.key,
                    args.title,
                    args.body,
                    event=args.event,
                    event_key=args.event_key,
                    labels=args.label,
                )
                print(f"vibey-gh: {'opened' if created else 'updated'} #{number} for {args.key}")
                return 0
            closed = tracker.resolve(args.key, args.comment)
        except (RuntimeError, TypeError, ValueError) as exc:
            print(f"vibey-gh: {exc}")
            return 1
        print(
            f"vibey-gh: closed #{closed} for {args.key}"
            if closed is not None
            else f"vibey-gh: nothing open for {args.key}"
        )
        return 0

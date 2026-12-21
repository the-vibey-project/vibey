# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import GhTransportInterface
from vibey.infrastructure.gh.services.interfaces.issue_triage_interface import IssueTriageInterface

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.ranked_issue import RankedIssue


class IssueTriage(IssueTriageInterface):
    """Deterministic, repeatable triage and ordering for open GitHub issues.

    The forge has no portable issue-order field.  The managed labels below are therefore
    the durable order: bumped issues first, then critical/high/medium/low, then oldest
    first within a band.  Re-running the sweep derives the same result from the whole
    open issue set and never treats issue text as executable input.

    Every call goes through one `GhTransportInterface`. The CLI hands in one that retries a
    transient forge failure (`[forge_retry]`, `vibey.infrastructure.gh.services.gh_retry`): each call here is a read, a
    `label create --force` or a label edit, so asking again changes nothing that the first
    attempt did not. A sweep failed twice in a day on a single 504 or GraphQL error.
    """

    TRIAGED = "vibey-gh:triaged"

    BUMPED = "vibey-gh:priority-bumped"

    PRIORITIES = ("critical", "high", "medium", "low")

    PRIORITY_LABELS = tuple(f"vibey-gh:priority-{value}" for value in PRIORITIES)

    MANAGED_LABELS = (TRIAGED, BUMPED, *PRIORITY_LABELS)

    LABEL_DEFINITIONS = {
        TRIAGED: ("6F42C1", "Issue has been classified by the hourly triage sweep"),
        BUMPED: ("B60205", "Operator-promoted issue; outranks ordinary priority"),
        "vibey-gh:priority-critical": ("B60205", "Highest issue priority"),
        "vibey-gh:priority-high": ("D93F0B", "High issue priority"),
        "vibey-gh:priority-medium": ("FBCA04", "Medium issue priority"),
        "vibey-gh:priority-low": ("C5DEF5", "Low issue priority"),
    }

    @staticmethod
    def _names(issue: dict[str, Any]) -> set[str]:
        return {
            str(x.get("name", "")) if isinstance(x, dict) else str(x)
            for x in issue.get("labels", [])
        }

    @staticmethod
    def classify(issue: dict[str, Any]) -> str:
        """Classify from explicit severity labels first, then conservative title signals."""
        names = IssueTriage._names(issue)
        for priority in IssueTriage.PRIORITIES:
            if f"priority: {priority}" in names or f"vibey-gh:priority-{priority}" in names:
                return priority
        text = f"{issue.get('title', '')} {issue.get('body', '')}".casefold()
        if any(word in text for word in ("security", "data loss", "release blocker", "outage")):
            return "critical"
        if any(word in text for word in ("bug", "broken", "crash", "regression", "failure")):
            return "high"
        if any(word in text for word in ("feature", "support", "add", "improve")):
            return "medium"
        return "low"

    @staticmethod
    def _run(*args: str, transport: GhTransportInterface | None = None) -> None:
        result = (transport or GhTransport()).run(args)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "GitHub command failed")

    @staticmethod
    def ensure_labels(transport: GhTransportInterface | None = None) -> None:
        for name, (colour, description) in IssueTriage.LABEL_DEFINITIONS.items():
            IssueTriage._run(
                "label",
                "create",
                name,
                "--color",
                colour,
                "--description",
                description,
                "--force",
                transport=transport,
            )

    @staticmethod
    def fetch_open_issues(
        limit: int = 1000, transport: GhTransportInterface | None = None
    ) -> list[dict[str, Any]]:
        value = (transport or GhTransport()).json(
            [
                "issue",
                "list",
                "--state",
                "open",
                "--limit",
                str(limit),
                "--json",
                "number,title,body,labels,createdAt",
            ]
        )
        return [item for item in value or [] if isinstance(item, dict)]

    @staticmethod
    def rank(issue: dict[str, Any]) -> RankedIssue:
        from vibey.infrastructure.gh.models.ranked_issue import RankedIssue

        return RankedIssue(
            number=int(issue["number"]),
            title=str(issue.get("title") or ""),
            priority=IssueTriage.classify(issue),
            bumped=IssueTriage.BUMPED in IssueTriage._names(issue),
            created_at=str(issue.get("createdAt") or ""),
        )

    @staticmethod
    def triage(
        issues: list[dict[str, Any]] | None = None, transport: GhTransportInterface | None = None
    ) -> list[RankedIssue]:
        """Reconcile every open issue and return the complete ordered list."""
        IssueTriage.ensure_labels(transport)
        if issues is None:
            issues = IssueTriage.fetch_open_issues(transport=transport)
        ranked = sorted((IssueTriage.rank(issue) for issue in issues), key=lambda x: x.rank)
        for item in ranked:
            desired = [
                IssueTriage.TRIAGED,
                IssueTriage.BUMPED if item.bumped else f"vibey-gh:priority-{item.priority}",
            ]
            args = ["issue", "edit", str(item.number)]
            for label in IssueTriage.MANAGED_LABELS:
                if label not in desired:
                    args += ["--remove-label", label]
            for label in desired:
                args += ["--add-label", label]
            IssueTriage._run(*args, transport=transport)
        return ranked

    @staticmethod
    def set_bump(issue: int, bumped: bool, transport: GhTransportInterface | None = None) -> None:
        """Explicitly promote or remove promotion, then leave ordinary triage to the sweep."""
        IssueTriage.ensure_labels(transport)
        args = ["issue", "edit", str(issue)]
        if bumped:
            args += ["--add-label", IssueTriage.BUMPED]
        else:
            args += ["--remove-label", IssueTriage.BUMPED]
        IssueTriage._run(*args, transport=transport)

    @staticmethod
    def summary(items: list[RankedIssue]) -> str:
        lines = ["### Issue triage order", "", "| Rank | Issue | Priority |", "|---:|---|---|"]
        lines += [
            f"| {i} | #{item.number} {item.title} | {'bumped' if item.bumped else item.priority} |"
            for i, item in enumerate(items, 1)
        ]
        return "\n".join(lines) + "\n"

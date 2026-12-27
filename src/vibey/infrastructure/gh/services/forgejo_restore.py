# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Forgejo calls a restore needs beyond the forge-neutral adapter's verbs (#1575).

It is also the reader of the re-capture: the same listings serve the preflight and the
comparison, and each object is kept as Forgejo returned it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, ClassVar
from urllib.parse import quote

from vibey.infrastructure.gh.models.forge_read import ForgeRead
from vibey.infrastructure.gh.services.forge_class import ForgeClass
from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.forgejo_restore_interface import (
    ForgejoRestoreInterface,
)


@dataclass(frozen=True)
class ForgejoRestore(ForgejoRestoreInterface):
    """One Forgejo repository, as the target of a restore."""

    #: Where each class is listed. Reviews are listed one change request at a time.
    LISTINGS: ClassVar[dict[str, str]] = {
        "label": "labels",
        "milestone": "milestones?state=all",
        "issue": "issues?state=all",
        "change-request": "pulls?state=all",
        "comment": "issues/comments",
        "release": "releases",
        "tag": "tags",
    }

    root: WorkingDirectory
    repository: str
    transport: ForgeTransportInterface
    per_page: int = 50
    max_pages: int = 10_000
    forge: str = "forgejo"

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        """A whole listing: a restored repository is always re-read from the start."""
        del since
        spec = ForgeClass.named(forge_class)
        rows, problem = self.listing(spec.name)
        if problem:
            return ForgeRead(spec.name, spec.native_class, problem=problem)
        observations = []
        for row in rows:
            native_id = row.get(spec.id_field)
            if native_id is None or native_id == "":
                missing = f"the forge listed a {spec.native_class} with no `{spec.id_field}`"
                return ForgeRead(spec.name, spec.native_class, problem=missing)
            observations.append((str(native_id), row))
        return ForgeRead(spec.name, spec.native_class, tuple(observations))

    def listing(self, forge_class: str) -> tuple[list[dict[str, Any]], str]:
        if forge_class != "review":
            return self._pages(self.LISTINGS[forge_class])
        pulls, problem = self._pages(self.LISTINGS["change-request"])
        rows: list[dict[str, Any]] = []
        for pull in pulls:
            found, failed = self._pages(f"pulls/{pull.get('number')}/reviews")
            if failed:
                return [], failed
            rows.extend(found)
        return rows, problem

    def has_branch(self, branch: str) -> tuple[bool, str]:
        found, problem = self._found(f"branches/{quote(branch, safe='')}")
        return found is not None, problem

    def has_commit(self, sha: str) -> tuple[bool, str]:
        found, problem = self._found(f"git/commits/{quote(sha, safe='')}")
        return found is not None, problem

    def tag_commit(self, tag: str) -> tuple[str, str]:
        found, problem = self._found(f"tags/{quote(tag, safe='')}")
        return str(((found or {}).get("commit") or {}).get("sha") or ""), problem

    def create_milestone(
        self, title: str, description: str, state: str, due_on: str | None
    ) -> tuple[bool, str]:
        payload: dict[str, Any] = {"title": title, "description": description, "state": state}
        if due_on:
            payload["due_on"] = due_on
        _, problem = self._post("milestones", payload)
        return not problem, problem

    def create_review(self, number: int, body: str) -> tuple[str, str]:
        value, problem = self._post(f"pulls/{number}/reviews", {"body": body, "event": "COMMENT"})
        if problem:
            return "", problem
        if not value.get("id"):
            return "", "Forgejo did not return the new review's id"
        return str(value["id"]), ""

    def create_release(
        self, tag: str, *, title: str, body: str, draft: bool, prerelease: bool
    ) -> tuple[bool, str]:
        payload = {
            "tag_name": tag,
            "name": title,
            "body": body,
            "draft": draft,
            "prerelease": prerelease,
        }
        _, problem = self._post("releases", payload)
        return not problem, problem

    def _path(self, rest: str) -> str:
        return f"repos/{quote(self.repository, safe='/')}/{rest}"

    def _post(self, rest: str, payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
        args = [self._path(rest), "POST", json.dumps(payload)]
        value, problem = self.transport.survey(args, cwd=self.root)
        return (value if isinstance(value, dict) else {}), problem

    def _found(self, rest: str) -> tuple[dict[str, Any] | None, str]:
        """One object, `None` without a problem when the forge says it is not there."""
        value, problem = self.transport.survey([self._path(rest)], cwd=self.root)
        if problem.startswith("Forgejo API error 404:"):
            return None, ""
        if problem:
            return None, problem
        if not isinstance(value, dict):
            return None, f"Forgejo answered {rest} with something other than an object"
        return value, ""

    def _pages(self, rest: str) -> tuple[list[dict[str, Any]], str]:
        """Every object of a paged listing. Only an empty page ends the walk."""
        separator = "&" if "?" in rest else "?"
        rows: list[dict[str, Any]] = []
        for page in range(1, self.max_pages + 1):
            path = self._path(f"{rest}{separator}page={page}&limit={self.per_page}")
            value, problem = self.transport.survey([path], cwd=self.root)
            if problem:
                return [], problem
            if not isinstance(value, list):
                return [], f"Forgejo answered {rest} with something other than a list"
            if not value:
                return rows, ""
            rows.extend(item for item in value if isinstance(item, dict))
        return [], f"the target listed more than {self.max_pages} pages of {rest}"

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An in-memory Forgejo at the transport: the REST paths a replay and a re-capture use.

Paging is honoured and capped, and issues list open ones only unless `state=all` is asked
for, as a real server does.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any
from urllib.parse import parse_qs, unquote


class FakeForgejo:
    executable = "http (forgejo)"

    def __init__(self, repository: str, *, cap: int = 50) -> None:
        self.base = f"repos/{repository}"
        self.cap = cap
        self.labels: list[dict[str, Any]] = []
        self.issues: list[dict[str, Any]] = []
        self.comments: list[dict[str, Any]] = []
        self.milestones: list[dict[str, Any]] = []
        self.pulls: list[dict[str, Any]] = []
        self.reviews: list[dict[str, Any]] = []
        self.releases: list[dict[str, Any]] = []
        self.tags: list[dict[str, Any]] = []
        #: The git history a mirror would have carried.
        self.branches: set[str] = set()
        self.commits: set[str] = set()
        self.refuse: tuple[str, str] | None = None
        self.writes = 0

    def survey(self, args: Sequence[str], *, cwd: Any = None, stdin: Any = None):
        del cwd, stdin
        path, _, query = args[0].partition("?")
        method = args[1] if len(args) > 1 else "GET"
        body = json.loads(args[2]) if len(args) > 2 and args[2] else {}
        rest = path.removeprefix(self.base + "/")
        if self.refuse == (method, rest):
            return None, "Forgejo API error 500: refused"
        if method == "GET":
            if rest.startswith(("branches/", "git/commits/", "tags/")):
                return self._one(rest)
            return self._listed(rest, parse_qs(query)), ""
        self.writes += 1
        return self._written(method, rest, body), ""

    def _one(self, rest: str) -> tuple[dict[str, Any] | None, str]:
        name = unquote(rest.split("/", 2 if rest.startswith("git/") else 1)[-1])
        if rest.startswith("branches/") and name in self.branches:
            return {"name": name}, ""
        if rest.startswith("git/commits/") and name in self.commits:
            return {"sha": name}, ""
        for tag in self.tags:
            if rest.startswith("tags/") and tag["name"] == name:
                return dict(tag), ""
        return None, "Forgejo API error 404: Not Found"

    def _listed(self, rest: str, query: dict[str, list[str]]) -> list[dict[str, Any]]:
        linked = [{**pull, "pull_request": {"merged": False}} for pull in self.pulls]
        rows = {
            "labels": self.labels,
            "issues": sorted([*self.issues, *linked], key=lambda row: row["number"]),
            "issues/comments": self.comments,
            "milestones": self.milestones,
            "pulls": self.pulls,
            "releases": self.releases,
            "tags": self.tags,
        }.get(rest, [])
        if rest.startswith("pulls/"):
            number = rest.split("/")[1]
            rows = [r for r in self.reviews if r["pull_request_url"].endswith(f"/{number}")]
        if rest == "issues" and query.get("state") != ["all"]:
            rows = [row for row in rows if row["state"] == "open"]
        size = min(int(query.get("limit", [self.cap])[0]), self.cap)
        start = (int(query.get("page", [1])[0]) - 1) * size
        return [dict(row) for row in rows[start : start + size]]

    def _written(self, method: str, rest: str, body: dict[str, Any]) -> dict[str, Any]:
        parts = rest.split("/")
        number = len(self.issues) + len(self.pulls) + 1
        if rest == "milestones":
            row = {"id": 300 + len(self.milestones), **body}
            self.milestones.append(row)
        elif rest == "releases":
            row = {"id": 400 + len(self.releases), **body}
            self.releases.append(row)
        elif rest == "tags":
            row = {"name": body["tag_name"], "commit": {"sha": body["target"]}}
            self.tags.append(row)
        elif rest == "pulls":
            row = {**body, "id": 800 + number, "number": number, "state": "open", "labels": []}
            row.update(base={"ref": body["base"]}, head={"ref": body["head"]})
            self.pulls.append(row)
        elif parts[0] == "pulls" and method == "PATCH":
            row = self._numbered(parts[1])
            row.update(body)
        elif parts[0] == "pulls":
            url = f"https://forge.invalid/{self.base}/pulls/{parts[1]}"
            row = {"id": 600 + len(self.reviews), "pull_request_url": url, **body}
            self.reviews.append(row)
        elif parts[0] == "issues" and parts[-1] == "labels":
            row = self._numbered(parts[1])
            held = [item["name"] for item in row["labels"]]
            row["labels"] += [
                item
                for item in self.labels
                if item["name"] in body["labels"] and item["name"] not in held
            ]
        elif rest == "labels":
            row = {"id": 500 + len(self.labels), **body, "color": body["color"].lstrip("#")}
            self.labels.append(row)
        elif parts[0] == "labels":
            row = next(item for item in self.labels if item["id"] == int(parts[1]))
            row.update(body, color=body["color"].lstrip("#"))
        elif rest == "issues":
            named = [item for item in self.labels if item["id"] in body.get("labels", [])]
            row = {**body, "id": 900 + number, "number": number, "state": "open", "labels": named}
            self.issues.append(row)
        elif method == "PATCH":
            row = self._numbered(parts[1])
            row.update(body)
        else:
            url = f"https://forge.invalid/{self.base}/issues/{parts[1]}"
            row = {"id": 700 + len(self.comments), "issue_url": url, **body}
            self.comments.append(row)
        return dict(row)

    def _numbered(self, number: str) -> dict[str, Any]:
        return next(r for r in [*self.issues, *self.pulls] if r["number"] == int(number))

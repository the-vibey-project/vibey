# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An in-memory Forgejo at the transport: the REST paths a replay and a re-capture use.

Paging is honoured and capped, and issues list open ones only unless `state=all` is asked
for, as a real server does.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any
from urllib.parse import parse_qs


class FakeForgejo:
    executable = "http (forgejo)"

    def __init__(self, repository: str, *, cap: int = 50) -> None:
        self.base = f"repos/{repository}"
        self.cap = cap
        self.labels: list[dict[str, Any]] = []
        self.issues: list[dict[str, Any]] = []
        self.comments: list[dict[str, Any]] = []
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
            return self._listed(rest, parse_qs(query)), ""
        self.writes += 1
        return self._written(method, rest, body), ""

    def _listed(self, rest: str, query: dict[str, list[str]]) -> list[dict[str, Any]]:
        rows = {"labels": self.labels, "issues": self.issues, "issues/comments": self.comments}.get(
            rest, []
        )
        if rest == "issues" and query.get("state") != ["all"]:
            rows = [row for row in rows if row["state"] == "open"]
        size = min(int(query.get("limit", [self.cap])[0]), self.cap)
        start = (int(query.get("page", [1])[0]) - 1) * size
        return [dict(row) for row in rows[start : start + size]]

    def _written(self, method: str, rest: str, body: dict[str, Any]) -> dict[str, Any]:
        parts = rest.split("/")
        if rest == "labels":
            row = {"id": 500 + len(self.labels), **body, "color": body["color"].lstrip("#")}
            self.labels.append(row)
        elif parts[0] == "labels":
            row = next(item for item in self.labels if item["id"] == int(parts[1]))
            row.update(body, color=body["color"].lstrip("#"))
        elif rest == "issues":
            number = len(self.issues) + 1
            named = [item for item in self.labels if item["id"] in body.get("labels", [])]
            row = {**body, "id": 900 + number, "number": number, "state": "open", "labels": named}
            self.issues.append(row)
        elif method == "PATCH":
            row = self.issues[int(parts[1]) - 1]
            row.update(body)
        else:
            url = f"https://forge.invalid/{self.base}/issues/{parts[1]}"
            row = {"id": 700 + len(self.comments), "issue_url": url, **body}
            self.comments.append(row)
        return dict(row)

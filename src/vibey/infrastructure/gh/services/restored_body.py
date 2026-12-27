# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The header a machine-restored issue or comment carries (#1575, Constitution III.4)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.restored_body_interface import (
    RestoredBodyInterface,
)


class RestoredBody(RestoredBodyInterface):
    """A visible notice, then a hidden marker naming the source object, then the body verbatim.

    The author is written without an `@`, so that restoring mentions nobody.
    """

    PREFIX = "<!-- vibey-restored: "
    SUFFIX = " -->"

    def compose(
        self,
        forge: str,
        repository: str,
        record: Mapping[str, Any],
        *,
        field: str = "body",
        note: str = "",
    ) -> str:
        payload = record["payload"]
        number = payload.get("number")
        what = f"{repository} #{number}" if number else repository
        account = payload.get("user") or payload.get("author") or {}
        author = account.get("login") or "an unknown account"
        written = payload.get("created_at") or payload.get("submitted_at") or "an unknown time"
        notice = (
            f"> Machine-restored by vibey from {forge} {what}."
            f" Originally written by `{author}` at {written}."
            f"{' ' + note if note else ''}"
        )
        marker = self.marker(forge, repository, record)
        return f"{notice}\n{marker}\n\n{payload.get(field) or ''}"

    def marker(self, forge: str, repository: str, record: Mapping[str, Any]) -> str:
        subject = f"{forge}:{repository} {record['class']}:{record['native_id']}"
        return f"{self.PREFIX}{subject}{self.SUFFIX}"

    def marked(self, body: str) -> str:
        _, found, rest = body.partition(self.PREFIX)
        subject, closed, _ = rest.partition(self.SUFFIX)
        return f"{self.PREFIX}{subject}{self.SUFFIX}" if found and closed else ""

    def original(self, body: str) -> str:
        marker = self.marked(body)
        if not marker:
            return body
        return body.partition(marker)[2].removeprefix("\n\n")

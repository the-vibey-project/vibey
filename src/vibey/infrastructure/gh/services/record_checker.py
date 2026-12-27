# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from typing import Any

from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.record_checker_interface import (
    RecordCheckerInterface,
)


class RecordChecker(RecordCheckerInterface):
    """The five checks one chain line must pass, shared by the store and the verifier.

    The store raises on the first failure so nothing is appended to a damaged chain; the
    verifier reports it. They must never disagree about what a good line is, so there is one
    implementation, and `fault` is the sentence both of them use.
    """

    def __init__(self, forge: str, repository: str, forge_class: str) -> None:
        self._forge = forge
        self._repository = repository
        self._class = forge_class

    def check(self, line: bytes, previous: str | None) -> tuple[dict[str, Any] | None, str]:
        """The record and an empty string if `line` is sound, else None and why it is not."""
        kind = self.kind(line, previous)
        if kind is None:
            return json.loads(line), ""
        return None, ForgeSnapshot._RECORD_FAULTS[kind].format(
            schema=ForgeSnapshot.RECORD_SCHEMA, forge_class=self._class
        )

    def kind(self, line: bytes, previous: str | None) -> str | None:
        """The member of `BREAK_KINDS` that names what is wrong with `line`, or None."""
        try:
            record = json.loads(line)
        except (UnicodeError, ValueError):
            record = None
        expected = {
            "schema": ForgeSnapshot.RECORD_SCHEMA,
            "forge": self._forge,
            "repository": self._repository,
            "class": self._class,
        }
        if (
            not isinstance(record, dict)
            or any(record.get(key) != value for key, value in expected.items())
            or not all(
                isinstance(record.get(key), str)
                for key in (
                    "native_class",
                    "native_id",
                    "captured_at",
                    "payload_sha256",
                    "sha256",
                )
            )
            or not (record.get("prev") is None or isinstance(record.get("prev"), str))
            or "payload" not in record
        ):
            return "malformed"
        if ForgeSnapshot.canonical_bytes(record) != line.removesuffix(b"\n"):
            return "non-canonical"
        body = {key: value for key, value in record.items() if key != "sha256"}
        if ForgeSnapshot.digest(body) != record["sha256"]:
            return "bad-seal"
        if ForgeSnapshot.digest(record["payload"]) != record["payload_sha256"]:
            return "bad-payload"
        if record["prev"] != previous:
            return "broken-link"
        return None

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.record_sealer_interface import (
    RecordSealerInterface,
)


class RecordSealer(RecordSealerInterface):
    """Builds and seals one repository's records, the same way for every store.

    A record sealed by the file store and one sealed by the vibey ledger must be the same
    bytes, or neither can be verified against the other.
    """

    def __init__(self, forge: str, repository: str) -> None:
        self._forge = forge
        self._repository = repository

    def seal(
        self,
        forge_class: str,
        native_class: str,
        native_id: str,
        captured_at: str,
        payload: Mapping[str, Any],
        prev: str | None,
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "schema": ForgeSnapshot.RECORD_SCHEMA,
            "forge": self._forge,
            "repository": self._repository,
            "class": forge_class,
            "native_class": native_class,
            "native_id": native_id,
            "captured_at": captured_at,
            "payload": payload,
            "payload_sha256": ForgeSnapshot.digest(payload),
            "prev": prev,
        }
        record["sha256"] = ForgeSnapshot.digest(record)
        return record

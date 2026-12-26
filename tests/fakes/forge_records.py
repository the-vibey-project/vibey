# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fake of the forge-record sink port (vibey#1573)."""

from collections.abc import Sequence

from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow
from vibey.application.engine.services.interfaces.forge_record_sink_interface import (
    ForgeRecordSinkInterface,
)


class InMemoryForgeRecordSink(ForgeRecordSinkInterface):
    def __init__(self) -> None:
        self.rows: dict[str, ForgeRecordRow] = {}
        self.manifests: list[tuple[str, str, str]] = []

    async def chain(self, forge: str, repository: str, forge_class: str) -> Sequence[str]:
        wanted = (forge, repository, forge_class)
        found = [
            row
            for row in self.rows.values()
            if (row.forge, row.repository, row.forge_class) == wanted
        ]
        return tuple(row.record for row in sorted(found, key=lambda row: row.position))

    async def append(self, rows: Sequence[ForgeRecordRow]) -> int:
        fresh = [row for row in rows if row.sha256 not in self.rows]
        taken = {(r.forge, r.repository, r.forge_class, r.position) for r in self.rows.values()}
        for row in fresh:
            if (row.forge, row.repository, row.forge_class, row.position) in taken:
                raise ValueError(f"position {row.position} of {row.forge_class} is taken")
        self.rows.update({row.sha256: row for row in fresh})
        return len(fresh)

    async def latest_manifest(self, forge: str, repository: str) -> str | None:
        found = [m for f, r, m in self.manifests if (f, r) == (forge, repository)]
        return found[-1] if found else None

    async def append_manifest(
        self, forge: str, repository: str, captured_at: str, manifest: str
    ) -> int:
        self.manifests.append((forge, repository, manifest))
        return sum((f, r) == (forge, repository) for f, r, _ in self.manifests)

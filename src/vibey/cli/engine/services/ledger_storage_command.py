# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey ledger tiers|archive|verify|restore` (vibey#114): resolve the project and its
`[ledger]` policy, run the storage service, print what was observed."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import asdict
from pathlib import Path
from uuid import UUID

import typer

from vibey.application.engine.services.interfaces.ledger_storage_interface import (
    LedgerStorageInterface,
)
from vibey.application.engine.services.ledger_storage import LedgerStorage
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.ledger_storage_command_interface import (
    LedgerStorageCommandInterface,
)
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding
from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy
from vibey.infrastructure.engine.repositories.blob_ledger_archive import BlobLedgerArchive
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines
from vibey.infrastructure.engine.services.segment_deep_verifier import SegmentDeepVerifier


class LedgerStorageCommand(LedgerStorageCommandInterface):
    NO_ARCHIVE = (
        "no blob surface is configured ([blob] url, access_key, secret_key): "
        "an in-memory archive would be lost when this command exits"
    )

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
    ) -> None:
        self._open_app = open_app

    async def tiers(self, project_id: UUID | None, *, as_json: bool) -> None:
        async with self._open_app() as resources:
            target, policy = await self._project(resources, project_id)
            status = await self._storage(resources).status(
                target, policy, archive=resources.blob_durable
            )
        if as_json:
            self._print_json(target, {**asdict(status), "unsealed": status.unsealed})
            return
        rotation = (
            "off ([ledger] standard_n is not declared)"
            if status.standard_n is None
            else f"newest {status.standard_n} records stay unsealed"
        )
        typer.echo(
            f"rotation: {rotation}; {status.segment_records} records a segment, {status.codec}"
        )
        typer.echo(f"raw: every record, seq 1..{status.latest_seq} (no row is ever removed here)")
        typer.echo(
            f"sealed: {status.segments} segments through seq {status.sealed_through}, "
            f"{status.plaintext_bytes} bytes stored as {status.stored_bytes}; "
            f"{status.unsealed} records not sealed"
        )
        archive = (
            f"not looked at: {self.NO_ARCHIVE}"
            if status.archived_through is None
            else f"bucket {status.archive_bucket}, head names seq {status.archived_through} "
            "(`vibey ledger verify` proves it)"
        )
        typer.echo(f"archive: {archive}")

    async def archive(self, project_id: UUID | None, *, as_json: bool) -> None:
        async with self._open_app() as resources:
            self._require_archive(resources)
            target, policy = await self._project(resources, project_id)
            report = await self._storage(resources).archive(target, bucket=policy.archive_bucket)
        if as_json:
            self._print_json(target, {**asdict(report), "ok": report.ok})
        else:
            typer.echo(
                f"{report.segments} sealed segments, {report.written} newly archived; "
                f"the archive holds seq 1..{report.archived_through}"
            )
            if not report.segments:
                typer.echo(
                    "nothing is sealed yet: declare [ledger] standard_n and run `vibey worker`"
                )
            self._print_findings("archive", report.findings)
        if not report.ok:
            raise typer.Exit(1)

    async def verify(self, project_id: UUID | None, *, deep: bool, as_json: bool) -> None:
        async with self._open_app() as resources:
            target, policy = await self._project(resources, project_id)
            report = await self._storage(resources).verify(
                target,
                bucket=policy.archive_bucket,
                archive=resources.blob_durable,
                deep=deep,
            )
        if as_json:
            self._print_json(target, {**asdict(report), "ok": report.ok})
        else:
            walk = "deep verify" if report.deep else "hash walk"
            typer.echo(
                f"database ({walk}): {report.segments} segments, records through seq "
                f"{report.latest_seq}: {'failed' if report.database_findings else 'ok'}"
            )
            self._print_findings("database", report.database_findings)
            if report.archived_through is None:
                typer.echo(f"archive: not checked: {self.NO_ARCHIVE}")
            else:
                typer.echo(
                    f"archive ({walk}): seq 1..{report.archived_through}: "
                    f"{'failed' if report.archive_findings else 'ok'}"
                )
                self._print_findings("archive", report.archive_findings)
        if not report.ok:
            raise typer.Exit(1)

    async def restore(
        self, project_id: UUID, *, out: Path, bucket: str | None, as_json: bool
    ) -> None:
        if out.exists():
            raise typer.BadParameter(f"{out} exists; restore never overwrites")
        async with self._open_app() as resources:
            self._require_archive(resources)
            if bucket is None:
                # The archive is restorable with no project row: the default bucket then.
                project = await resources.projects.get(project_id)
                config = {} if project is None else project.config
                bucket = LedgerRotationPolicy.from_config(config).archive_bucket
            result = await self._storage(resources).restore(project_id, bucket=bucket)
        if result.ok:
            self._write(out, result.events)
        if as_json:
            self._print_json(
                project_id,
                {
                    "ok": result.ok,
                    "records": len(result.events),
                    "out": str(out) if result.ok else None,
                    "findings": [asdict(found) for found in result.findings],
                },
            )
        elif result.ok:
            typer.echo(
                f"restored seq 1..{result.events[-1].seq} to {out} (unredacted; "
                "records newer than the archive are not in it)"
            )
        else:
            typer.echo(f"nothing restored from bucket {bucket}; nothing was written")
            self._print_findings("archive", result.findings)
        if not result.ok:
            raise typer.Exit(1)

    @staticmethod
    def _storage(resources: AppResources) -> LedgerStorageInterface:
        return LedgerStorage(
            ledger=resources.ledger,
            segments=resources.ledger_segments,
            archive=BlobLedgerArchive(resources.blob),
            verifier=SegmentDeepVerifier(),
        )

    def _require_archive(self, resources: AppResources) -> None:
        if not resources.blob_durable:
            typer.echo(self.NO_ARCHIVE, err=True)
            raise typer.Exit(1)

    @staticmethod
    async def _project(
        resources: AppResources, project_id: UUID | None
    ) -> tuple[UUID, LedgerRotationPolicy]:
        if project_id is None:
            project = await resources.projects.get_latest()
            if project is None:
                typer.echo("no projects found; create one with `vibey new` first")
                raise typer.Exit(1)
        else:
            project = await resources.projects.get(project_id)
            if project is None:
                typer.echo(f"unknown project {project_id}")
                raise typer.Exit(1)
        return project.project_id, LedgerRotationPolicy.from_config(project.config)

    @staticmethod
    def _write(out: Path, events: tuple[LedgerEvent, ...]) -> None:
        # Written aside and linked into place: a failed write leaves no file, and a file
        # that appeared meanwhile is not replaced. mkstemp makes it readable by its owner only.
        lines = LedgerLines.ledger_lines()
        handle, name = tempfile.mkstemp(dir=out.parent, prefix=".restore-")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.writelines(lines.encode(event) + "\n" for event in events)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(name, out)
        finally:
            os.unlink(name)

    @staticmethod
    def _print_json(project_id: UUID, fields: dict[str, object]) -> None:
        typer.echo(json.dumps({"project_id": str(project_id), **fields}, sort_keys=True))

    @staticmethod
    def _print_findings(where: str, findings: tuple[SegmentWalkFinding, ...]) -> None:
        for found in findings:
            typer.echo(f"  {where} seq {found.seq}: {found.kind.value}: {found.detail}")

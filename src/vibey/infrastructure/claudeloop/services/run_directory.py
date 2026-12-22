# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.domain.claudeloop.services.handoff_marker import HandoffMarker
from vibey.infrastructure.claudeloop.models.run_meta import RunMeta
from vibey.infrastructure.claudeloop.services.interfaces.run_directory_interface import (
    RunDirectoryInterface,
)


class RunDirectory(RunDirectoryInterface):
    """Filesystem layout for one autonomous run's control plane."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.inbox = root / "inbox"
        self.events_path = root / "events.jsonl"
        self.meta_path = root / "meta.json"
        self.savepoints_path = root / "savepoints.jsonl"
        self.stop_summary_path = root / "stop-summary.md"
        self.lock_path = root / "run.lock"

    @classmethod
    def create(
        cls,
        runs_root: Path,
        *,
        cwd: Path,
        plan_path: Path | None = None,
        run_id: str | None = None,
    ) -> RunDirectory:
        """Create a fresh run directory.

        ``run_id`` lets an orchestrator name the run up front instead of
        scraping it from stderr after the process exits. That matters when
        several runs are in flight at once: "the newest directory under
        runs/" is a race, and there is no other way to attach to a run while
        it is still going.
        """
        from vibey.infrastructure.claudeloop.services.rundir import Rundir

        if run_id is None:
            run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        else:
            run_id = Rundir.validate_run_id(run_id)
        directory = cls(runs_root / run_id)
        directory.root.mkdir(parents=True, exist_ok=False)
        directory.inbox.mkdir()
        (directory.root / "resources").mkdir()
        (directory.root / "memories").mkdir()
        (directory.root / "artifacts").mkdir()
        (directory.root / "snapshots").mkdir()
        meta = RunMeta(
            run_id=run_id,
            pid=os.getpid(),
            cwd=str(cwd.resolve()),
            started_at=datetime.now(UTC).isoformat(),
            plan_path=str(plan_path.resolve()) if plan_path else None,
        )
        directory.write_meta(meta)
        directory.events_path.touch()
        directory.savepoints_path.touch()
        return directory

    @classmethod
    def open_existing(cls, path: Path) -> RunDirectory:
        directory = cls(path)
        if not directory.meta_path.is_file():
            raise FileNotFoundError(f"not a claudeloop run directory: {path}")
        return directory

    def write_meta(self, meta: RunMeta) -> None:
        # Replaced, never rewritten in place: `status`, `stop` and `tail` poll this file while
        # the run updates it. The name is unique because more than one process may write.
        staged = self.root / f"meta.json.{uuid.uuid4().hex}.tmp"
        try:
            staged.write_text(json.dumps(meta.to_dict(), indent=2) + "\n", encoding="utf-8")
            os.replace(staged, self.meta_path)
        finally:
            staged.unlink(missing_ok=True)

    def read_meta(self) -> RunMeta:
        data = json.loads(self.meta_path.read_text(encoding="utf-8"))
        return RunMeta.from_dict(data)

    def update_meta(self, **kwargs: Any) -> RunMeta:
        meta = self.read_meta()
        for key, value in kwargs.items():
            setattr(meta, key, value)
        self.write_meta(meta)
        return meta

    def write_stop_summary(self, markdown: str) -> Path:
        self.stop_summary_path.write_text(markdown, encoding="utf-8")
        return self.stop_summary_path

    @property
    def handoff_marker_path(self) -> Path:
        return self.root / HandoffMarker.HANDOFF_MARKER_FILENAME

    def write_handoff_marker(self, marker: HandoffMarker) -> Path:
        """Write the marker atomically, as the last act of a wind-down.

        tmp-then-replace so a reader never sees a partial marker: its whole
        purpose is to assert that the artifacts it names are on disk, and a
        truncated one would assert that falsely.
        """
        target = self.handoff_marker_path
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(marker.to_json(), encoding="utf-8")
        os.replace(tmp, target)
        return target

    @property
    def resources_root(self) -> Path:
        return self.root / "resources"

    @property
    def snapshots_root(self) -> Path:
        return self.root / "snapshots"

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.application.claudeloop.services.interfaces.null_snapshot_sink_interface import (
    NullSnapshotSinkInterface,
)
from vibey.domain.claudeloop.services.snapshot_ref import SnapshotRef


class _NullSnapshotSink(NullSnapshotSinkInterface):
    def emit(
        self,
        reason: SnapshotRef.SnapshotReason,
        *,
        context: dict[str, Any] | None = None,
        bundle: bool | None = None,
    ) -> None:
        del reason, context, bundle
        return None

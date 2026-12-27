# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from vibey.application.codexloop.contracts.run_result import RunResult
from vibey.cli.codexloop.services.interfaces.render_support_interface import RenderSupportInterface
from vibey.domain.codexloop.models.thread_ref import ThreadRef


class RenderSupport(RenderSupportInterface):
    """Human-readable rendering of CLI results."""

    @staticmethod
    def render_result(result: RunResult) -> str:
        status = "done" if result.success else result.reason
        thread = result.thread_id or "-"
        return f"{status}  turns={result.turns}  thread={thread}"

    @staticmethod
    def render_threads(threads: Sequence[ThreadRef]) -> str:
        if not threads:
            return "No threads recorded."
        return "\n".join(
            f"{ref.thread_id}\t{ref.model}\t{ref.cwd}\t{ref.started_at.isoformat()}"
            for ref in threads
        )

    @staticmethod
    def render_runs(records: Sequence[Mapping[str, object]]) -> str:
        if not records:
            return "No runs."
        return "\n".join(str(record.get("run_id", "-")) for record in records)

    @staticmethod
    def render_status(record: Mapping[str, object] | None) -> str:
        if record is None:
            return "No runs."
        return json.dumps(dict(record), indent=2, default=str)

    @staticmethod
    def render_logs(text: str) -> str:
        return text if text else "No logs."

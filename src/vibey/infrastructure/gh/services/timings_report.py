# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.services.interfaces.timings_report_interface import (
    TimingsReportInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.timings_group import TimingsGroup


@dataclass(frozen=True)
class TimingsReport(TimingsReportInterface):
    """Every group's timings, what was read, what was skipped and when
    (`TimingsReportInterface`, by shape)."""

    read_at: str
    paths: tuple[str, ...]
    read: tuple[str, ...]
    skipped: tuple[tuple[str, str], ...]
    groups: tuple[TimingsGroup, ...] = field(default_factory=tuple)

    def as_json(self) -> dict[str, Any]:
        return {
            "read_at": self.read_at,
            "paths": list(self.paths),
            "read": list(self.read),
            "skipped": [{"path": path, "why": why} for path, why in self.skipped],
            "groups": [group.as_json() for group in self.groups],
        }

    def render(self) -> str:
        lines = [
            (
                f"Sovereign review request timings: {len(self.read)} local-review outcome"
                f" record(s) from {len(self.paths)} path(s), {len(self.skipped)} file(s)"
                f" skipped; read {self.read_at}"
            ),
        ]
        if not self.groups:
            lines.append("No local-review outcome records were found, so nothing is reported.")
        else:
            lines.append(
                "Rates are Ollama's own counters (prompt_eval_count / prompt_eval_duration,"
                " eval_count / eval_duration) from answered review requests, never a slot"
                " probe; percentiles are nearest-rank."
            )
        for group in self.groups:
            lines.append("")
            lines.extend(group.render())
        if self.skipped:
            lines.append("")
            lines.append("Skipped, never counted:")
            for path, why in self.skipped:
                lines.append(f"  {path}: {why}")
        return "\n".join(lines) + "\n"

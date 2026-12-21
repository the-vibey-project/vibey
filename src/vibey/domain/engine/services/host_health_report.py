# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from datetime import UTC, datetime

from vibey.domain.engine.models.host_health import HostHealth
from vibey.domain.engine.models.host_health_summary import HostHealthSummary
from vibey.domain.engine.services.interfaces.host_health_report_interface import (
    HostHealthReportInterface,
)


class HostHealthReport(HostHealthReportInterface):
    """Declared by `interfaces/host_health_interface.py`."""

    def newest(self, text: str) -> HostHealthSummary | None:
        found: HostHealthSummary | None = None
        for line in text.splitlines():
            summary = self._parse(line)
            if summary is not None and (found is None or summary.measured_at >= found.measured_at):
                found = summary
        return found

    @staticmethod
    def _parse(line: str) -> HostHealthSummary | None:
        try:
            raw = json.loads(line)
        except ValueError:
            return None
        if not isinstance(raw, dict) or raw.get("schema") != HostHealth.SCHEMA:
            return None
        try:
            measured = datetime.fromisoformat(str(raw["measured_at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            return None
        counts: dict[str, int] = {}
        for figure in raw.get("figures", []):
            status = str(figure.get("status", "unknown"))
            counts[status] = counts.get(status, 0) + 1
        host = raw.get("host", {})
        name = " · ".join(
            str(host[key]) for key in ("model", "chip", "os") if host.get(key)
        ) or str(host.get("fingerprint", "unknown host"))
        forecast = raw.get("forecast", {})
        return HostHealthSummary(
            measured_at=measured.astimezone(UTC),
            host=name,
            counts=counts,
            binding=forecast.get("binding"),
            replace_by=forecast.get("replace_by"),
            earliest=forecast.get("earliest"),
            latest=forecast.get("latest"),
            warning=bool(forecast.get("warning", False)),
            drivers=tuple(d for d in forecast.get("drivers", []) if isinstance(d, dict)),
            hypotheses=tuple(str(h) for h in forecast.get("hypotheses", [])),
        )

    def doctor_lines(
        self,
        summary: HostHealthSummary | None,
        *,
        source: str,
        now: datetime,
        max_age_days: int,
        required: bool,
    ) -> tuple[list[str], bool]:
        mark = "FAIL" if required else "WARN"
        if summary is None:
            return (
                [
                    f"{mark} {'host-health':<20} no host-health record at {source} -- {HostHealth.INSTALL_HINT}"
                ],
                not required,
            )
        age = (now - summary.measured_at).total_seconds() / 86400
        counts = ", ".join(f"{n} {s}" for s, n in sorted(summary.counts.items()))
        fresh = age <= max_age_days
        state = "PASS" if fresh else mark
        lines = [
            f"{state} {'host-health':<20} newest record {summary.measured_at.date().isoformat()}"
            f" ({age:.1f} days old) on {summary.host}: {counts} ({source})"
        ]
        if not fresh:
            lines[0] += f" -- older than {max_age_days} days: is the weekly unit loaded?"
        lines.append(self._forecast_line(summary))
        for driver in summary.drivers:
            if driver.get("state") in HostHealth.ATTENTION:
                detail = driver.get("reason") or (
                    f"{driver.get('value')} against {driver.get('threshold')}"
                )
                lines.append(
                    f"WARN {'host-health-driver':<20} {driver.get('label')}: {driver.get('state')}"
                    f" ({detail})"
                )
        # Offered by the record as hypotheses, never as findings: printed as notes, and they
        # never change the verdict.
        lines.extend(f"NOTE {'host-health-hypothesis':<20} {text}" for text in summary.hypotheses)
        return lines, fresh or not required

    @staticmethod
    def _forecast_line(summary: HostHealthSummary) -> str:
        if summary.binding is None:
            waiting = sum(1 for d in summary.drivers if d.get("state") == "insufficient-history")
            return (
                f"PASS {'host-health-forecast':<20} no driver projects a replacement date yet"
                f" ({waiting} trend driver(s) still gathering weekly history)"
            )
        label = next(
            (str(d.get("label")) for d in summary.drivers if d.get("id") == summary.binding),
            summary.binding,
        )
        mark = "WARN" if summary.warning else "PASS"
        return (
            f"{mark} {'host-health-forecast':<20} replace by {summary.replace_by}"
            f" ({summary.earliest} to {summary.latest or 'not bounded'}), bound by {label}"
        )

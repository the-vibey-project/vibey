# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey install`'s report of the local stack (#685). It formats; it decides nothing."""

from __future__ import annotations

from collections.abc import Mapping

from vibey.cli.engine.services.interfaces.local_stack_presenter_interface import (
    LocalStackPresenterInterface,
)
from vibey.domain.engine.models.local_stack_report import LocalStackReport


class LocalStackPresenter(LocalStackPresenterInterface):
    def lines(self, report: LocalStackReport, hints: Mapping[str, str] | None = None) -> list[str]:
        out = [f"host: {report.host_label}"]
        for one in report.reports:
            out.append(f"{one.key:<16} {one.state.value.upper():<14} {one.detail}")
            if not one.ok and one.fix:
                out.append(f"{'':<16} fix: {one.fix}")
            hint = (hints or {}).get(one.key)
            if one.ok and hint:
                out.append(f"{'':<16} then: {hint}")
        not_ok = sum(1 for one in report.reports if not one.ok)
        out.append("all ready" if not not_ok else f"{not_ok} of {len(report.reports)} not ready")
        return out

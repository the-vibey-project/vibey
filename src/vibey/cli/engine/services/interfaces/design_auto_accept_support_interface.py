# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DesignAutoAcceptSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.design_auto_accept_report import DesignAutoAcceptReport


@runtime_checkable
class DesignAutoAcceptSupportInterface(Protocol):
    @staticmethod
    def auto_accept_design_lines(report: DesignAutoAcceptReport) -> list[str]:
        """The one line a sweep has to say, if any."""
        ...

    @staticmethod
    def auto_accept_design_startup_line(spec_path: str | None) -> str:
        """Said once at startup: what the flag will do, so it is never a surprise."""
        ...

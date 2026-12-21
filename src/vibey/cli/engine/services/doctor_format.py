# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.cli.engine.services.interfaces.doctor_format_interface import DoctorFormatInterface
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus


class DoctorFormat(DoctorFormatInterface):
    """The text of the lines that are built from fields, in the one place that builds them."""

    @staticmethod
    def engine_line(engine_id: str, installed: bool, version: str | None, auth_ok: bool) -> str:
        status = "installed" if installed else "NOT INSTALLED"
        auth = "auth OK" if auth_ok else "auth FAIL"
        return f"{engine_id:<16} {status:<14} v{version or '?':<10} {auth}"

    @staticmethod
    def conformance_line(name: str, ok: bool, detail: str) -> str:
        mark = "PASS" if ok else "FAIL"
        return f"  {mark} {name}{f' — {detail}' if detail else ''}"

    @staticmethod
    def postgres_state(status: PostgresStatus) -> str:
        if not status.installed:
            return "NOT INSTALLED"
        if not status.supported:
            return "UNSUPPORTED"
        if not status.running:
            return "NOT READY"
        return "READY"

    @classmethod
    def postgres_line(cls, status: PostgresStatus) -> str:
        version = f"v{status.version}" if status.version is not None else "v?"
        return f"postgresql      {cls.postgres_state(status):<14} {version:<8} {status.detail}"

    @staticmethod
    def cluster_line(mark: str, name: str, detail: str) -> str:
        return f"{mark} {name:<20} {detail}"

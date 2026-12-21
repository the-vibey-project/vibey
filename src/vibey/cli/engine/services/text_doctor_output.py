# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Sequence

import typer

from vibey.cli.engine.services.doctor_format import DoctorFormat
from vibey.cli.engine.services.interfaces.doctor_output_interface import DoctorOutputInterface
from vibey.cli.engine.services.interfaces.text_doctor_output_interface import (
    TextDoctorOutputInterface,
)
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus


class TextDoctorOutput(TextDoctorOutputInterface, DoctorOutputInterface):
    """Prints exactly what `vibey doctor` has always printed."""

    def note(self, text: str) -> None:
        typer.echo(f"note: {text}")

    def error(self, text: str) -> None:
        typer.echo(text)

    def say(self, text: str) -> None:
        typer.echo(text)

    def lines(self, lines: Sequence[str]) -> None:
        for line in lines:
            typer.echo(line)

    def engine(self, engine_id: str, installed: bool, version: str | None, auth_ok: bool) -> None:
        typer.echo(DoctorFormat.engine_line(engine_id, installed, version, auth_ok))

    def engine_detail(self, detail: str) -> None:
        typer.echo(f"  detail: {detail}")

    def conformance(self, name: str, ok: bool, detail: str) -> None:
        typer.echo(DoctorFormat.conformance_line(name, ok, detail))

    def recorded(self, engine_id: str, kind: str) -> None:
        typer.echo(f"  recorded {kind} for {engine_id}")

    def postgres(self, status: PostgresStatus) -> None:
        typer.echo(DoctorFormat.postgres_line(status))

    def postgres_detail(self, detail: str) -> None:
        typer.echo(f"  detail: {detail}")

    def cluster_check(self, mark: str, name: str, detail: str) -> None:
        typer.echo(DoctorFormat.cluster_line(mark, name, detail))

    def captured_sync(self, run: Callable[[], bool]) -> bool:
        return run()

    def finish(self, ok: bool) -> None:
        return None

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import io
import json
from collections.abc import Callable, Sequence
from contextlib import redirect_stdout
from dataclasses import replace
from typing import Any

import typer

from vibey.cli.engine.services.doctor_finding import DoctorFinding
from vibey.cli.engine.services.doctor_format import DoctorFormat
from vibey.cli.engine.services.doctor_line_parser import DoctorLineParser
from vibey.cli.engine.services.interfaces.doctor_output_interface import DoctorOutputInterface
from vibey.cli.engine.services.interfaces.json_doctor_output_interface import (
    JsonDoctorOutputInterface,
)
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus


class JsonDoctorOutput(JsonDoctorOutputInterface, DoctorOutputInterface):
    """Keeps what `doctor` finds and prints it as one document at the end.

    stdout carries only that document. Notes and refusals go to stderr, so a program reading
    stdout never has to skip a line.
    """

    def __init__(self, *, cluster: bool = False, parser: DoctorLineParser | None = None) -> None:
        self._cluster = cluster
        self._parser = parser or DoctorLineParser()
        self._findings: list[DoctorFinding] = []
        self._engines: list[dict[str, Any]] = []
        self._postgres: dict[str, object] | None = None
        self._notes: list[str] = []

    def note(self, text: str) -> None:
        self._notes.append(text)
        typer.echo(f"note: {text}", err=True)

    def error(self, text: str) -> None:
        typer.echo(text, err=True)

    def say(self, text: str) -> None:
        self._add(text)

    def lines(self, lines: Sequence[str]) -> None:
        for line in lines:
            self._add(line)

    def _add(self, text: str) -> None:
        previous = self._findings[-1] if self._findings else None
        if text[:1].isspace() and previous is not None and previous.line is None:
            joined = f"{previous.detail}\n{text.strip()}" if previous.detail else text.strip()
            self._findings[-1] = replace(previous, detail=joined)
        else:
            self._findings.append(self._parser.parse(text))

    def engine(self, engine_id: str, installed: bool, version: str | None, auth_ok: bool) -> None:
        self._engines.append(
            {
                "engine_id": engine_id,
                "installed": installed,
                "version": version,
                "auth_ok": auth_ok,
                "detail": None,
                "conformance": [],
                "recorded": None,
            }
        )

    def engine_detail(self, detail: str) -> None:
        self._engines[-1]["detail"] = detail

    def conformance(self, name: str, ok: bool, detail: str) -> None:
        self._engines[-1]["conformance"].append({"name": name, "ok": ok, "detail": detail})

    def recorded(self, engine_id: str, kind: str) -> None:
        self._engines[-1]["recorded"] = kind

    def postgres(self, status: PostgresStatus) -> None:
        self._postgres = {
            "state": DoctorFormat.postgres_state(status),
            "version": str(status.version) if status.version is not None else None,
            "ready": status.ready,
            "detail": status.detail,
        }

    def postgres_detail(self, detail: str) -> None:
        return None  # already the `detail` of the postgresql entry

    def cluster_check(self, mark: str, name: str, detail: str) -> None:
        self._findings.append(DoctorFinding(name, mark, detail))

    def captured_sync(self, run: Callable[[], bool]) -> bool:
        printed = io.StringIO()
        with redirect_stdout(printed):
            ok = run()
        self.lines(printed.getvalue().splitlines())
        return ok

    def finish(self, ok: bool) -> None:
        document: dict[str, object] = {
            "ok": ok,
            "mode": "cluster" if self._cluster else "local",
            "checks": [finding.document() for finding in self._findings],
        }
        if not self._cluster:
            document["engines"] = self._engines
            document["postgresql"] = self._postgres
        document["notes"] = self._notes
        typer.echo(json.dumps(document, indent=2))

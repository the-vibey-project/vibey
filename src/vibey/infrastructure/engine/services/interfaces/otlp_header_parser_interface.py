# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of `infrastructure/otlp_exporter_factory.py` (ADR-0016). Interfaces declare; they
never consume."""

from __future__ import annotations

from typing import Protocol


class OtlpHeaderParserInterface(Protocol):
    """`k=v,k2=v2` (the OpenTelemetry environment-variable form) to a header mapping."""

    def parse(self, raw: str | None, *, source: str) -> dict[str, str]: ...

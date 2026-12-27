# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.probe_verdict import ProbeVerdict


@runtime_checkable
class ProbeVerdictReaderInterface(Protocol):
    """Reads a probe process's exit code and output into a verdict. Pure."""

    def read(self, exit_code: int, stdout: str) -> ProbeVerdict: ...

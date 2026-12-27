# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams of local slot calibration (`vibey.infrastructure.gh.services.slots`, ADR-0016, sub-doctrine 9.b).

How many runs of one local model fit on one device at once is a number read from that
device (8.j), never assumed. Calibration touches four things a test must be able to replace
exactly -- the machine's own reports, an Ollama runner, the server process being swept, and
the evidence written to disk -- and each is a declared seam here. The decisions that read the
numbers (the verdict and the gate) are declared too, so a caller holds them to a contract
rather than to an implementation. Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class OllamaClientInterface(Protocol):
    """One Ollama runner, spoken to over its HTTP API."""

    base_url: str

    def version(self) -> str:
        """The runner's version, or `""` when it does not answer."""
        ...

    def loaded(self) -> list[dict[str, Any]] | None:
        """What `/api/ps` says is resident; `None` when it could not be read -- never `[]`,
        which is a reading ("nothing is loaded")."""
        ...

    def digest(self, model: str) -> str:
        """The digest `/api/tags` states for `model`, or `""`."""
        ...

    def chat(self, body: Mapping[str, Any], timeout_s: float) -> tuple[int, dict[str, Any]]:
        """POST `/api/chat`: the HTTP status and the decoded answer (an `error` key when
        the runner refused; status 0 when nothing answered at all)."""
        ...

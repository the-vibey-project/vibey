# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SessionSummary:
    """What a load needs without reading a session's log: its newest `seq` (0 before any
    event), and the payloads of its newest `mode`, `attach` and `title` events. Untrusted data,
    as every stored event is."""

    newest_seq: int
    mode: Mapping[str, Any] | None
    attach: Mapping[str, Any] | None
    title: Mapping[str, Any] | None

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Llm` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class LlmInterface(Protocol):
    @staticmethod
    def wire_log_path(explicit: Path | None) -> Path:
        """The file to read: `--file`, else `VIBEY_LLM_WIRE_LOG`, else where `-ddd` writes."""
        ...

    @staticmethod
    def tail(
        file: Path | None = ...,
        all_calls: bool = ...,
        follow: bool = ...,
        raw: bool = ...,
        max_chars: int | None = ...,
    ) -> None:
        """Follow the conversation with the local model, in every phase, as it happens."""
        ...

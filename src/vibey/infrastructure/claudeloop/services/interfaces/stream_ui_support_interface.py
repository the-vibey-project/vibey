# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StreamUiSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.models.stream_ui_state import StreamUiState
    from vibey.infrastructure.claudeloop.services.interfaces.buffering_stream_ui_interface import (
        BufferingStreamUiInterface,
    )


@runtime_checkable
class StreamUiSupportInterface(Protocol):
    @staticmethod
    def iter_event_records(path: Path) -> Iterator[dict[str, Any]]: ...

    @staticmethod
    def dump_transcript(path: Path, *, file: Any = ...) -> None:
        """Plain chronological transcript for non-TTY replay."""
        ...

    @staticmethod
    def run_textual_app(
        *,
        events_path: Path,
        follow: bool = ...,
        replay: bool = ...,
        speed: float = ...,
        initial: StreamUiState | None = ...,
        live_source: BufferingStreamUiInterface | None = ...,
    ) -> None:
        """Launch the full-screen Textual app (requires a TTY)."""
        ...

    @staticmethod
    def follow_events_plain(
        path: Path, *, poll_seconds: float = ..., follow: bool = ...
    ) -> None: ...

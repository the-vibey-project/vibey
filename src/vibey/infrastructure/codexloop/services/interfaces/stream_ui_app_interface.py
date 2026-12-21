# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StreamUiApp` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class StreamUiAppInterface(Protocol):
    def compose(self) -> Any: ...

    def on_mount(self) -> None: ...

    @staticmethod
    def run_stream_ui(path: Path) -> None:
        """Blocking entry used by the CLI ``--stream-ui`` flag."""
        ...

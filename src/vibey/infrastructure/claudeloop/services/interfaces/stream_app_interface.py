# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StreamApp` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class StreamAppInterface(Protocol):
    def compose(self) -> Any: ...

    def on_mount(self) -> None: ...

    def on_ready(self) -> None:
        """Start the periodic ticks only once the DOM is fully composed."""
        ...

    def on_unmount(self) -> None:
        """Prevent periodic callbacks from touching widgets during teardown."""
        ...

    def action_toggle_pause(self) -> None: ...

    def action_toggle_play(self) -> None: ...

    def action_prev_turn(self) -> None: ...

    def action_next_turn(self) -> None: ...

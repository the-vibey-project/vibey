# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class VibeyReplayAppInterface(Protocol):
    current_step: int

    is_playing: bool

    def compose(self) -> object: ...

    def watch_current_step(self, step: int) -> None: ...

    def action_next_step(self) -> None: ...

    def action_prev_step(self) -> None: ...

    def action_toggle_play(self) -> None: ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class TierManagerInterface(Protocol):
    def reconcile_tiers(self, project_id: object, config: object) -> tuple[int, int]: ...

    def get_event(self, project_id: object, seq: int) -> object: ...

    def get_range(self, project_id: object, from_seq: int, to_seq: int) -> tuple[object, ...]: ...

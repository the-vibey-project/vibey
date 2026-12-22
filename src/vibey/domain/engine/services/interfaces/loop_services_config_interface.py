# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[loop_services]`: the two loops' settings."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface


@runtime_checkable
class LoopServicesConfigInterface(Protocol):
    @property
    def root(self) -> str: ...

    @property
    def state_dir(self) -> str: ...

    @property
    def sovereignloop(self) -> LoopConfigInterface: ...

    @property
    def paidloop(self) -> LoopConfigInterface: ...

    def for_loop(self, loop: Loop) -> LoopConfigInterface: ...

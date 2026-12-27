# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the `vibey loop` group offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.loop_service_command_interface import (
        LoopServiceCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.loop_submit_command_interface import (
        LoopSubmitCommandInterface,
    )


@runtime_checkable
class LoopSupportInterface(Protocol):
    """Builds the commands behind `vibey loop`."""

    @classmethod
    def submit_instance(cls) -> LoopSubmitCommandInterface: ...

    @classmethod
    def service_instance(cls) -> LoopServiceCommandInterface: ...

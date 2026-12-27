# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobDispatch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.job_dispatch_codec_interface import (
        JobDispatchCodecInterface,
    )


@runtime_checkable
class JobDispatchInterface(Protocol):
    @property
    def message_id(self) -> str: ...

    @classmethod
    def job_dispatch_codec(cls) -> JobDispatchCodecInterface: ...

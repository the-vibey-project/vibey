# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConfigSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.runner_identity import RunnerIdentity


@runtime_checkable
class ConfigSupportInterface(Protocol):
    @classmethod
    def gptossloop(cls) -> RunnerIdentity: ...

    @classmethod
    def qwenloop(cls) -> RunnerIdentity: ...

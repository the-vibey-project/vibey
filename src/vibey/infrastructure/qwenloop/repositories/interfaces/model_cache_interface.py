# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelCache` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.model_profile import ModelProfile


@runtime_checkable
class ModelCacheInterface(Protocol):
    def profile_dir(self, profile: ModelProfile) -> Path: ...

    def install(self, profile: ModelProfile) -> Path: ...

    def verify(self, profile: ModelProfile) -> Path: ...

    def installed(self, profile: ModelProfile) -> Path | None: ...

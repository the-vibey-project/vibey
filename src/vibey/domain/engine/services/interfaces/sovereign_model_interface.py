# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SovereignModel` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.sovereign_model_interface import (
        SovereignModelInterface,
    )
    from vibey.domain.engine.services.interfaces.sovereign_models_interface import (
        SovereignModelsInterface,
    )


@runtime_checkable
class SovereignModelInterface(Protocol):
    @classmethod
    def sovereign_models(cls) -> tuple[SovereignModelInterface, ...]: ...

    @classmethod
    def sovereign_catalog(cls) -> SovereignModelsInterface: ...

    @classmethod
    def default_sovereign_tag(cls) -> str: ...

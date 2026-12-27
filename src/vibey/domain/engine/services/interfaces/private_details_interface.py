# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PrivateDetails` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.private_detail_patterns_interface import (
        PrivateDetailPatternsInterface,
    )


@runtime_checkable
class PrivateDetailsInterface(Protocol):
    @classmethod
    def private_details(cls) -> PrivateDetailPatternsInterface: ...

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.review_composer_port_interface import (
    ReviewComposerPortInterface,
)


@runtime_checkable
class ReviewComposerInterface(ReviewComposerPortInterface, Protocol):
    """The concrete two-lane review composer."""

    def compose(
        self,
        paid: Mapping[str, Any] | None,
        *,
        half: str,
        sovereign: Mapping[str, Any] | None = ...,
        head_sha: str = ...,
    ) -> dict[str, Any]: ...

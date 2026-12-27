# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.review_contract_port_interface import (
    ReviewContractPortInterface,
)


@runtime_checkable
class ReviewContractInterface(ReviewContractPortInterface, Protocol):
    """The concrete review contract's complete field-split surface."""

    def json_schema(self, halves: Iterable[str] | None = ...) -> dict[str, object]: ...

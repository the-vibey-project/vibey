# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol, TypeVar, runtime_checkable

T = TypeVar("T")


@runtime_checkable
class ValidatedAskInterface(Protocol):
    """One question in JSON mode, its answer checked, and one re-ask naming what failed."""

    async def ask(
        self,
        system: str,
        user: str,
        schema: Mapping[str, object],
        *,
        subject: str,
        decode: Callable[[dict[str, object]], Any],
    ) -> Any:
        """`decode`'s result for an answer that fits `schema`, or `ModelAnswerRejected`
        (vibey.domain.engine.errors) once the re-ask has failed too."""
        ...

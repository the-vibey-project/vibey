# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.built_case import BuiltCase


@runtime_checkable
class FindingMatcherInterface(Protocol):
    """The matching rule: whether a finding is about a planted defect."""

    def same_path(self, said: str, path: str) -> bool:
        """`said` names `path`: equal once an `a/`, `b/` or `./` prefix is dropped, or
        either ends with the other at a `/`."""
        ...

    def located(self, finding: Mapping[str, Any], built: BuiltCase) -> bool:
        """On the case's file, and either its `line` within `line_tolerance` of the planted
        lines or its words quoting one of the case's anchors."""
        ...

    def classed(self, finding: Mapping[str, Any], keywords: Sequence[str]) -> bool:
        """Its words use one of the class's keywords, case-insensitively."""
        ...

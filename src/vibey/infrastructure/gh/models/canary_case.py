# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.canary_edit import CanaryEdit
from vibey.infrastructure.gh.models.review_canary_interface_support import (
    ReviewCanaryInterfaceSupport,
)


@dataclass(frozen=True)
class CanaryCase:
    """A pull-request diff, as edits to one file at the corpus pin: a defect of
    `defect_class` that a finding quoting one of `anchors` would be about, or a control."""

    id: str
    kind: str
    path: str
    how: str
    edits: tuple[CanaryEdit, ...]
    defect_class: str = ""
    anchors: tuple[str, ...] = ()

    @property
    def is_defect(self) -> bool:
        return self.kind == ReviewCanaryInterfaceSupport.DEFECT

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.param_kind import ParamKind


@dataclass(slots=True, frozen=True)
class ParamSpec:
    """One parameter of an operation.

    `sensitive` marks a secret value; `personal` marks a person's private detail (SD-01 §1). Both
    are redacted wherever the request is recorded.
    """

    name: str
    kind: ParamKind
    sensitive: bool = False
    personal: bool = False

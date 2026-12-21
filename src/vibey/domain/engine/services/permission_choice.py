# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.permission_kind import PermissionKind
from vibey.domain.engine.services.interfaces.permission_choice_interface import (
    PermissionChoiceInterface,
)


@dataclass(frozen=True, slots=True)
class PermissionChoice(PermissionChoiceInterface):
    """One option offered for a gate; `answer` is None for the option that answers nothing."""

    option_id: str
    name: str
    kind: PermissionKind
    answer: Mapping[str, Any] | None

    def option(self) -> dict[str, Any]:
        """The `PermissionOption` this choice is on the wire."""
        return {"optionId": self.option_id, "name": self.name, "kind": self.kind.value}

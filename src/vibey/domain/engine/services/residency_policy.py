# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.domain.engine.models.model_choice import ModelChoice
from vibey.domain.engine.models.model_declaration import ModelDeclaration
from vibey.domain.engine.models.residency import Residency
from vibey.domain.engine.services.interfaces.residency_policy_interface import (
    ResidencyPolicyInterface,
)


class ResidencyPolicy(ResidencyPolicyInterface):
    """Choose a model based on residency and declared model windows."""

    def choose(
        self,
        *,
        resident: str | None,
        default: str | None,
        declared: Sequence[ModelDeclaration],
        model_pin: str | None,
        min_context: int | None,
    ) -> ModelChoice | None:
        order: list[tuple[str | None, str]] = [
            (resident, Residency.CHOSEN_RESIDENT),
            (default, Residency.CHOSEN_DEFAULT),
            *((d.name, Residency.CHOSEN_FIRST_DECLARED) for d in declared),
        ]
        for name, reason in order:
            if name is not None and self._can_carry(name, declared, model_pin, min_context):
                switched = resident is not None and name != resident
                return ModelChoice(model=name, switched=switched, reason=reason)
        return None

    @staticmethod
    def _can_carry(
        name: str,
        declared: Sequence[ModelDeclaration],
        model_pin: str | None,
        min_context: int | None,
    ) -> bool:
        declaration = next((d for d in declared if d.name == name), None)
        if declaration is None:
            return False
        if model_pin is not None and name != model_pin:
            return False
        return min_context is None or declaration.context_window >= min_context

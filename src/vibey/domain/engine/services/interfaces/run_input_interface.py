# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunInput` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.run_input_rule_interface import (
        RunInputRuleInterface,
    )


@runtime_checkable
class RunInputInterface(Protocol):
    @classmethod
    def run_input_rule(cls) -> RunInputRuleInterface: ...

    @classmethod
    def digest_of_instance(cls) -> Any: ...

    @classmethod
    def valid_name_instance(cls) -> Any: ...

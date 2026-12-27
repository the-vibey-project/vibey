# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ScalarParam` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import inspect
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ScalarParamInterface(Protocol):
    @staticmethod
    def is_scalar_annotation(annotation: Any) -> bool: ...

    @staticmethod
    def typer_type_for_annotation(annotation: Any) -> Any:
        """Map a (possibly stringified) scalar annotation to a Typer/Click type."""
        ...

    @staticmethod
    def scalar_parameters(signature: inspect.Signature) -> tuple[ScalarParamInterface, ...]: ...

    @staticmethod
    def build_call_kwargs(
        signature: inspect.Signature, *, json_payload: dict[str, Any], scalar_values: dict[str, Any]
    ) -> dict[str, Any]: ...

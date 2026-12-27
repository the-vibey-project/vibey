# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OllamaVariant` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ollama_variant_policy_interface import (
        OllamaVariantPolicyInterface,
    )


@runtime_checkable
class OllamaVariantInterface(Protocol):
    @classmethod
    def ollama_variants(cls) -> OllamaVariantPolicyInterface: ...

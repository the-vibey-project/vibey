# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class ShadowEvidenceInterface(Protocol):
    def is_shadow(self, kind: object, payload: Mapping[str, object]) -> bool:
        """Whether this ledger event is shadow evidence, kept from DESIGN's prompts."""
        ...

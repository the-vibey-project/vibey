# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class StructuredRedactorInterface(Protocol):
    """Scrubs a nested value: secret-named keys whole, credential-shaped text in the rest."""

    def redact_string(self, value: str) -> str:
        """`value` with every credential-shaped run replaced by the marker."""
        ...

    def redact[T](self, value: Any) -> Any:
        """`value` with the value of every secret-named key replaced by the marker and every
        string, at any depth of dicts, lists and tuples, scrubbed of credential shapes."""
        ...

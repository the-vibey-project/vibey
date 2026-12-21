# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CheckoutViewInterface(Protocol):
    """A read-only view of a project's checkout, as DECOMPOSE may consult it."""

    def exists(self, path: str) -> bool:
        """Whether this checkout-relative path is a file or directory in the checkout.
        A path that escapes the checkout does not exist."""
        ...

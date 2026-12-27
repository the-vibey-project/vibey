# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.checkout_view_interface import (
        CheckoutViewInterface,
    )


@runtime_checkable
class CheckoutLocatorInterface(Protocol):
    """Finds the checkout a project's plan is verified against."""

    async def checkout(self, project_id: UUID) -> CheckoutViewInterface | None:
        """The project's checkout, or None when the project or its checkout is gone."""
        ...

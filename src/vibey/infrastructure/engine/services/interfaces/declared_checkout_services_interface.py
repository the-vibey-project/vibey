# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract of `DeclaredCheckoutServices`."""

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.checkout_services_interface import (
    CheckoutServicesInterface,
)


@runtime_checkable
class DeclaredCheckoutServicesInterface(CheckoutServicesInterface, Protocol):
    """The adapter that runs `[gates]`' service commands."""

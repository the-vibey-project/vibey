# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The skip store kept in a file."""

from typing import Protocol, runtime_checkable

from vibey.application.explorer.services.interfaces.skip_store_interface import SkipStoreInterface


@runtime_checkable
class JsonlSkipStoreInterface(SkipStoreInterface, Protocol):
    """The application's store port, as this adapter serves it."""

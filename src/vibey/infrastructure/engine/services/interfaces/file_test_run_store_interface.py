# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `FileTestRunStore` offers: the store port. Interfaces declare; they never consume."""

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)


@runtime_checkable
class FileTestRunStoreInterface(TestHarnessRunStoreInterface, Protocol):
    """The store port, kept in files under one directory."""

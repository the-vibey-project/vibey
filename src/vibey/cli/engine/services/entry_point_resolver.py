# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Import the callable a `module:attribute` entry-point target names."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from functools import reduce
from typing import cast

from vibey.cli.engine.services.interfaces.entry_point_resolver_interface import (
    EntryPointResolverInterface,
)


class EntryPointResolver(EntryPointResolverInterface):
    """Resolves by string, so this layer takes no static import of any other context."""

    def resolve(self, target: str) -> Callable[[], object]:
        module, _, attribute = target.partition(":")
        found = reduce(getattr, attribute.split("."), importlib.import_module(module))
        return cast("Callable[[], object]", found)

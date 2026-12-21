"""Import a standalone tool whose own `interfaces/` package shares its name with others.

Several script and tool directories (`scripts/`, the storm tools, ...) each carry a top-level
package named `interfaces`, and they are imported by path, not installed. Whichever is imported
first in a process wins the `sys.modules` entry, so a second tool's `from interfaces.x import`
fails with `No module named 'interfaces.x'` depending only on collection order. This evicts the
cached ones for the duration of a tool's import and puts them back afterwards.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from types import ModuleType


@contextmanager
def isolated_interfaces() -> Iterator[None]:
    held: dict[str, ModuleType] = {
        name: module
        for name, module in sys.modules.items()
        if name == "interfaces" or name.startswith("interfaces.")
    }
    for name in held:
        del sys.modules[name]
    try:
        yield
    finally:
        for name in [n for n in sys.modules if n == "interfaces" or n.startswith("interfaces.")]:
            del sys.modules[name]
        sys.modules.update(held)

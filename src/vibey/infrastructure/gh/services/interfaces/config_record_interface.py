# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import ClassVar, Protocol


class ConfigRecordInterface(Protocol):
    """Shared marker with an explicit introspection surface for TOML records."""

    __dataclass_fields__: ClassVar[Mapping[str, object]]

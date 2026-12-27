# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface lanes' broker names (ADR-0047 section 4).

Every exchange, queue and routing key a surface lane uses, under the configurable `[bus] prefix`
(sub-doctrine 12.c). They all live in the `<prefix>.surface` segment, which ADR-0047 section 16
reserves, so none can collide with the job names (`<prefix>.jobs.*`), the test names
(`<prefix>.tests.*`) or the run topology. The names are pure, so the domain owns them and its 100%
floor covers them.

Pure: no clock, no I/O, no async. Declaring any of them on a broker is the infrastructure's job.
"""

from __future__ import annotations

import functools
import re
from typing import Final

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
    SurfaceQueueNamesInterface,
)


class SurfaceQueueNames(SurfaceQueueNamesInterface):
    """The surface exchanges, queues and routing keys under one configurable prefix."""

    _PREFIX_RULE: Final = re.compile(r"[a-z][a-z0-9_-]{0,31}")

    """A bus prefix: a lowercase letter, then up to 31 of lowercase letters, digits, `_` and `-`."""

    def __init__(self, prefix: str = "vibey") -> None:
        if SurfaceQueueNames._PREFIX_RULE.fullmatch(prefix) is None:
            raise ValueError(f"bus prefix {prefix!r} must match ^[a-z][a-z0-9_-]{{0,31}}$")
        self._prefix = prefix

    def prefix(self) -> str:
        return self._prefix

    def request_exchange(self) -> str:
        return f"{self._prefix}.surface"

    def dead_exchange(self) -> str:
        return f"{self._prefix}.surface.dlx"

    def write_queue(self, surface: SurfaceName) -> str:
        return f"{self._prefix}.surface.{surface.value}"

    def read_queue(self, surface: SurfaceName) -> str:
        return f"{self._prefix}.surface.{surface.value}.read"

    def dead_queue(self, surface: SurfaceName) -> str:
        return f"{self._prefix}.surface.{surface.value}.dead"

    def lock_queue(self, surface: SurfaceName) -> str:
        return f"{self._prefix}.surface.{surface.value}.lock"

    def write_key(self, surface: SurfaceName) -> str:
        return surface.value

    def read_key(self, surface: SurfaceName) -> str:
        return f"{surface.value}.read"

    @classmethod
    @functools.cache
    def surface_queue_names(cls) -> SurfaceQueueNames:
        return SurfaceQueueNames()

    """The names under the default prefix. Stateless, so one instance serves."""

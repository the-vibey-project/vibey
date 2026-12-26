# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the environment probe. Interfaces declare; they never consume."""

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class EnvironmentProbeInterface(Protocol):
    def python_identity(self) -> str:
        """Implementation, version, platform and machine."""
        ...

    def distributions_digest(self) -> str:
        """One digest of every installed `name==version`."""
        ...

    async def database_version(self, environ: Mapping[str, str]) -> str:
        """The server's version, `unset` or `unreachable`."""
        ...

    async def probe(self, environ: Mapping[str, str]) -> tuple[Any, tuple[tuple[str, str], ...]]:
        """The `TestEnvironment` and the pass-through values it digests."""
        ...

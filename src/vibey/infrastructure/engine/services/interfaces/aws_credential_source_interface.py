# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AwsCredentialSource` offers. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AwsCredentialSourceInterface(Protocol):
    @property
    def secret_keys(self) -> tuple[str, ...]: ...

    async def environment(self) -> dict[str, str]: ...

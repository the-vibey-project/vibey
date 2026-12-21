# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeviceFingerprint` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DeviceFingerprintInterface(Protocol):
    def as_dict(self) -> dict[str, Any]: ...

    @property
    def missing(self) -> list[str]:
        """The fields this device would not state. Evidence cannot be keyed to a guess."""
        ...

    def key(self) -> str: ...

    def differences(self, recorded: Mapping[str, Any]) -> list[str]:
        """Each field on which `recorded` is not this device, in plain words."""
        ...

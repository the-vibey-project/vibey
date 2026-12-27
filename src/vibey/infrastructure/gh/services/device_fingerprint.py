# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any

from vibey.infrastructure.gh.services.interfaces.device_fingerprint_interface import (
    DeviceFingerprintInterface,
)


@dataclass(frozen=True)
class DeviceFingerprint(DeviceFingerprintInterface):
    """The device a calibration belongs to. Any field changing makes the evidence stale."""

    hardware: str
    processor: str
    memory_bytes: int
    accelerator: str
    os: str
    runtime: str
    model: str
    model_digest: str
    context_window: int

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def missing(self) -> list[str]:
        """The fields this device would not state. Evidence cannot be keyed to a guess."""
        return [name for name, value in self.as_dict().items() if value in ("", 0)]

    def key(self) -> str:
        canonical = json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()[:16]

    def differences(self, recorded: Mapping[str, Any]) -> list[str]:
        """Each field on which `recorded` is not this device, in plain words."""
        return [
            f"{name} was {recorded.get(name)!r}, is {value!r}"
            for name, value in self.as_dict().items()
            if recorded.get(name) != value
        ]

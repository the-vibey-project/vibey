# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeviceRegistry` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.paired_device import PairedDevice


@runtime_checkable
class DeviceRegistryInterface(Protocol):
    def all(self) -> tuple[PairedDevice, ...]:
        """Every paired device; none when the file does not exist yet."""
        ...

    def get(self, device_id: str) -> PairedDevice | None:
        """The device with `device_id`, or `None`."""
        ...

    def add(self, device: PairedDevice) -> None:
        """Adds `device`; an id already paired is refused."""
        ...

    def remove(self, device_id: str) -> PairedDevice | None:
        """Removes and returns the device, or `None` when it was not paired."""
        ...

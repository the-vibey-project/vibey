# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import os
from pathlib import Path

from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.engine.controllers.interfaces.device_registry_interface import (
    DeviceRegistryInterface,
)
from vibey.infrastructure.engine.models.devices import Devices
from vibey.infrastructure.engine.models.paired_device import PairedDevice


class DeviceRegistry(DeviceRegistryInterface):
    """The paired devices, in an owner-only file read afresh on every call.

    Declared by `interfaces/devices_interface.py::DeviceRegistryInterface`."""

    def __init__(self, state_dir: Path) -> None:
        self._dir = state_dir

    def all(self) -> tuple[PairedDevice, ...]:
        """Every paired device; none when the file does not exist yet."""
        path = self._dir / Devices.DEVICES_FILE
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            return ()
        with os.fdopen(fd) as handle:
            self._owned(os.fstat(handle.fileno()), path)
            data = json.loads(handle.read())
        rows = data.get("devices") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise ValueError(f"{path} does not list devices")
        return tuple(self._device(row, path) for row in rows)

    def get(self, device_id: str) -> PairedDevice | None:
        """The device with `device_id`, or `None`."""
        return next((d for d in self.all() if d.device_id == device_id), None)

    def add(self, device: PairedDevice) -> None:
        """Adds `device`; an id already paired is refused."""
        devices = self.all()
        if any(d.device_id == device.device_id for d in devices):
            raise ValueError(f"device {device.device_id} is already paired")
        self._write((*devices, device))

    def remove(self, device_id: str) -> PairedDevice | None:
        """Removes and returns the device, or `None` when it was not paired."""
        devices = self.all()
        found = next((d for d in devices if d.device_id == device_id), None)
        if found is not None:
            self._write(tuple(d for d in devices if d.device_id != device_id))
        return found

    def _write(self, devices: tuple[PairedDevice, ...]) -> None:
        self._dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._owned(os.lstat(self._dir), self._dir)
        staged = self._dir / f".{Devices.DEVICES_FILE}.{os.getpid()}.tmp"
        staged.unlink(missing_ok=True)
        fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        rows = [
            {
                "id": d.device_id,
                "name": d.name,
                "scopes": sorted(s.value for s in d.scopes),
                "key": d.key,
                "paired_at": d.paired_at,
            }
            for d in devices
        ]
        with os.fdopen(fd, "w") as handle:
            handle.write(json.dumps({"devices": rows}, indent=2))
        staged.replace(self._dir / Devices.DEVICES_FILE)

    @staticmethod
    def _device(row: object, path: Path) -> PairedDevice:
        if not isinstance(row, dict):
            raise ValueError(f"{path} holds a device that is not an object")
        device_id, name, key = row.get("id"), row.get("name"), row.get("key")
        scopes, paired_at = row.get("scopes"), row.get("paired_at")
        if (
            not isinstance(device_id, str)
            or not isinstance(name, str)
            or not isinstance(key, str)
            or not isinstance(scopes, list)
            or not all(isinstance(s, str) for s in scopes)
            or not isinstance(paired_at, int | float)
        ):
            raise ValueError(f"{path} holds a malformed device")
        return PairedDevice(
            device_id=device_id,
            name=name,
            scopes=HubScopeSupport.hub_scopes().parse(frozenset(scopes)),
            key=key,
            paired_at=float(paired_at),
        )

    @staticmethod
    def _owned(status: os.stat_result, path: Path) -> None:
        if status.st_uid != os.getuid():
            raise PermissionError(f"{path} belongs to another account; refusing to use it")
        if status.st_mode & 0o077:
            raise PermissionError(f"{path} is open to other accounts; refusing to use it")

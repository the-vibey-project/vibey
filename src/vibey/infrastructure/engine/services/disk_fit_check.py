# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Refuse, before the first byte, a write that will not fit (issue #1609)."""

import math
import shutil
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

from vibey.domain.engine.models.disk_fit import DiskFit
from vibey.domain.engine.models.disk_fit_settings import DiskFitSettings
from vibey.domain.engine.models.insufficient_disk_error import InsufficientDiskError
from vibey.infrastructure.engine.services.interfaces.disk_fit_check_interface import (
    DiskFitCheckInterface,
)


class DiskFitCheck(DiskFitCheckInterface):
    """Compares a declared size with the free space where it would be written. The caller
    passes the bytes still to be written, so a resumed download counts only what is left."""

    def __init__(
        self,
        settings: DiskFitSettings | None = None,
        free_bytes: Callable[[Path], int] | None = None,
    ) -> None:
        self._settings = settings or DiskFitSettings()
        self._free_bytes = free_bytes or self._disk_free_bytes

    def check(self, required_bytes: int, target: Path) -> DiskFit:
        if required_bytes < 0:
            raise ValueError("the required size cannot be negative")
        try:
            available: int | None = self._free_bytes(self._existing(target))
        except OSError:
            available = None
        return DiskFit(
            target=str(target),
            required_bytes=math.ceil(Fraction(self._settings.headroom) * required_bytes),
            reserve_bytes=self._settings.reserve_bytes,
            available_bytes=available,
        )

    def require(self, required_bytes: int, target: Path) -> DiskFit:
        fit = self.check(required_bytes, target)
        if fit.fits:
            return fit
        available = (
            "unknown (the free space could not be read)"
            if fit.available_bytes is None
            else self._size(fit.available_bytes)
        )
        raise InsufficientDiskError(
            f"not enough disk space at {fit.target}: required {self._size(fit.required_bytes)}"
            f" plus a reserve of {self._size(fit.reserve_bytes)}, available {available}."
            " Nothing was written.",
            fit,
        )

    @staticmethod
    def _existing(target: Path) -> Path:
        """The target, or its nearest ancestor that exists: it may not be created yet."""
        for path in (target, *target.parents):
            if path.exists():
                return path
        raise FileNotFoundError(f"no part of {target} exists")

    @staticmethod
    def _disk_free_bytes(path: Path) -> int:
        return shutil.disk_usage(path).free

    @staticmethod
    def _size(count: int) -> str:
        """The figure for a person, with the exact byte count beside it."""
        value = float(count)
        unit = "B"
        for larger in ("KiB", "MiB", "GiB", "TiB"):
            if value < 1024:
                break
            value /= 1024
            unit = larger
        return f"{value:.1f} {unit} ({count} bytes)"

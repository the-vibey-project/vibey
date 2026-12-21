# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from vibey.infrastructure.engine.controllers.interfaces.advertisement_interface import (
    AdvertisementInterface,
)

if TYPE_CHECKING:
    pass


class Advertisement(AdvertisementInterface):
    """One running advertisement; `close` withdraws it.

    Declared by `interfaces/mdns_interface.py::AdvertisementInterface`."""

    def __init__(self, zc: Any, info: Any) -> None:
        self._zc = zc
        self._info = info

    async def close(self) -> None:
        await self._zc.async_unregister_service(self._info)
        await self._zc.async_close()

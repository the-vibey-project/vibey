# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.advertisement_interface import (
        AdvertisementInterface,
    )


@runtime_checkable
class MdnsAdvertiserInterface(Protocol):
    """Announces a hub that listens on the LAN; never a loopback one."""

    async def advertise(
        self,
        *,
        instance: str,
        server: str,
        port: int,
        addresses: Sequence[str],
        fingerprint: str,
        api_version: str,
    ) -> AdvertisementInterface:
        """Registers `_vibey._tcp` and returns the handle that withdraws it."""
        ...

    @staticmethod
    def lan_addresses(names: frozenset[str]) -> list[str]:
        """The non-loopback IP addresses among `names`."""
        ...

    @staticmethod
    def instance() -> str:
        """The instance name to advertise."""
        ...

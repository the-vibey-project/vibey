# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MdnsAdvertiser` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.advertisement_interface import (
        AdvertisementInterface,
    )


@runtime_checkable
class MdnsAdvertiserInterface(Protocol):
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
        """Registers the service and returns the handle that withdraws it. Loopback addresses are never announced; with none left the call refuses, since an advertisement nobody can reach says something false."""
        ...

    @staticmethod
    def lan_addresses(names: frozenset[str]) -> list[str]:
        """The IP addresses among `names` that are not loopback, sorted."""
        ...

    @staticmethod
    def instance() -> str:
        """This computer's short host name, the instance name a browser shows."""
        ...

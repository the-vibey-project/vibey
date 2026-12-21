# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.advertisement_interface import (
        AdvertisementInterface,
    )
from vibey.infrastructure.engine.controllers.advertisement import Advertisement
from vibey.infrastructure.engine.controllers.interfaces.mdns_advertiser_interface import (
    MdnsAdvertiserInterface,
)
from vibey.infrastructure.engine.controllers.mdns import Mdns


class MdnsAdvertiser(MdnsAdvertiserInterface):
    """Announces a hub listening on the LAN.

    Declared by `interfaces/mdns_interface.py::MdnsAdvertiserInterface`."""

    def __init__(self, *, module: Callable[[], Any] = Mdns._zeroconf) -> None:
        self._module = module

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
        """Registers the service and returns the handle that withdraws it. Loopback
        addresses are never announced; with none left the call refuses, since an
        advertisement nobody can reach says something false."""
        packed = [
            ipaddress.ip_address(a).packed
            for a in addresses
            if not ipaddress.ip_address(a).is_loopback
        ]
        if not packed:
            raise ValueError("nothing on the LAN to advertise: every address is loopback")
        zeroconf = self._module()
        info = zeroconf.ServiceInfo(
            Mdns.SERVICE_TYPE,
            f"{instance}.{Mdns.SERVICE_TYPE}",
            addresses=packed,
            port=port,
            properties={"fp": fingerprint, "api": api_version, "tls": "1"},
            server=f"{server.removesuffix('.local').removesuffix('.')}.local.",
        )
        zc = zeroconf.asyncio.AsyncZeroconf()
        await zc.async_register_service(info)
        return Advertisement(zc, info)

    @staticmethod
    def lan_addresses(names: frozenset[str]) -> list[str]:
        """The IP addresses among `names` that are not loopback, sorted."""
        found: list[str] = []
        for name in names:
            try:
                address = ipaddress.ip_address(name)
            except ValueError:
                continue
            if not address.is_loopback:
                found.append(str(address))
        return sorted(found)

    @staticmethod
    def instance() -> str:
        """This computer's short host name, the instance name a browser shows."""
        return socket.gethostname().split(".")[0] or "vibey"

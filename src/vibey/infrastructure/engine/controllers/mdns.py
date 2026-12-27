# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from vibey.infrastructure.engine.controllers.interfaces.mdns_interface import MdnsInterface

if TYPE_CHECKING:
    pass


class Mdns(MdnsInterface):
    """Advertising the hub on the LAN as `_vibey._tcp` (mDNS/DNS-SD, ADR-0068).

    A device finds the hub by browsing `_vibey._tcp.local.`: the advertisement carries the
    instance name, the port, the certificate fingerprint and the API version, so a client can
    show which computer it found and check, before pairing, that the fingerprint matches the
    QR code. The advertisement says where the hub is; it grants nothing -- every request is
    still authenticated, and a device still has to pair.

    Only a hub that listens on the LAN advertises. `vibey serve` on loopback (the default)
    never calls this: announcing a service nobody on the LAN can reach would be a false
    statement about the computer (10.f). `zeroconf` ships in the optional `hub` extra and is
    imported only when advertising starts, so every other `vibey` command works without it.
    """

    SERVICE_TYPE: Final = "_vibey._tcp.local."

    @staticmethod
    def _zeroconf() -> Any:
        """The `zeroconf` module, imported on first use.

        Module-level by design: the default of `MdnsAdvertiser`'s `module` seam, which tests
        replace with a fake. A class would add a name and nothing else (ADR-0016)."""
        import zeroconf
        import zeroconf.asyncio  # noqa: F401 - binds `zeroconf.asyncio` for the caller

        return zeroconf

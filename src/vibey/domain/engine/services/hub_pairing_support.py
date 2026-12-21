# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.hub_pairing_support_interface import (
    HubPairingSupportInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.hub_pairing_policy import HubPairingPolicy


class HubPairingSupport(HubPairingSupportInterface):
    """Pairing a device with the hub, and what a paired device's request must prove (ADR-0068).

    A device is never trusted for where it is (SD-01 §2: being on the network proves
    nothing). It is trusted for what it holds:

    - **Pairing.** The host shows a 6-digit code, valid for `PAIRING_TTL_SECONDS`, with the
      scopes the host chose (never empty: deny by default, 10.c). A device that presents the
      code in time receives a per-device key once; the code is spent by the first claim. The
      pairing URI the host shows as a QR code carries the hub's certificate fingerprint, so
      the device's first TLS connection trusts that certificate and no other.
    - **Every request after.** A device signs each request: its id, a timestamp within
      `SIGNATURE_WINDOW_SECONDS` of the host's clock, a nonce it never reuses, and the
      SHA-256 of the body, over the method, path and query (`canonical`). There is no
      session, so every action -- a `spend` answer included -- is verified on its own, and a
      revoked device is refused at its next request.

    Pure: no I/O, no clock, no randomness. The caller supplies the digits and the time.
    """

    PAIRING_TTL_SECONDS: Final = 120.0

    """How long a pairing code is good for: two minutes (the plan's figure)."""

    CODE_DIGITS: Final = 6

    """A pairing code's length, in decimal digits."""

    MAX_WRONG_CLAIMS: Final = 5

    """Wrong codes the hub accepts before it withdraws every open offer: with a million
codes and five guesses, a guesser's chance is one in two hundred thousand."""

    SIGNATURE_WINDOW_SECONDS: Final = 60.0

    """How far a signed request's timestamp may be from the host's clock, either way."""

    PAIRING_SCHEME: Final = "vibey-pair"

    """The URI scheme the QR code carries."""

    @classmethod
    @functools.cache
    def hub_pairing(cls) -> HubPairingPolicy:
        from vibey.domain.engine.services.hub_pairing_policy import HubPairingPolicy

        return HubPairingPolicy()

    """The policy every pairing adapter consults. Stateless, so one instance serves."""

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Devices:
    """Paired devices: where their keys live, and how a device's signed request is checked.

    **The registry.** `<state_dir>/devices.json`, mode 0600 in the hub's 0700 directory,
    holds each paired device's id, name, scopes and key -- the same trust as the host's own
    token file beside it (`local_token.py`), since whoever reads either can act as its holder.
    It is read on every request, so revoking a device (removing it here) refuses that
    device's very next request, in this process and any other hub on the host. Pairing and
    revocation are also written to the ledger (`pairing.py`); the registry is what
    authentication reads, the ledger is the history.

    **A device's request** carries four headers -- `x-vibey-device`, `x-vibey-timestamp`,
    `x-vibey-nonce`, `x-vibey-signature` -- and the signature is HMAC-SHA256 under the
    device's key over `HubPairingPolicy.canonical`, verified by vibey_bootstrap's
    `verify_hmac_signature` (the dogfood rule). A stale timestamp, a nonce already seen from
    that device, an unknown device or a wrong signature proves nothing.
    """

    DEVICES_FILE: Final = "devices.json"

    DEVICE_PREFIX: Final = "device:"

    """A device principal's name is this prefix and its id; the host's is `host`."""

    MAX_NONCES: Final = 10_000

    """The most unexpired nonces remembered. When full, a new nonce is refused rather than
an old one forgotten: forgetting one would let its request be replayed."""

    HEADERS: Final = ("x-vibey-device", "x-vibey-timestamp", "x-vibey-nonce", "x-vibey-signature")

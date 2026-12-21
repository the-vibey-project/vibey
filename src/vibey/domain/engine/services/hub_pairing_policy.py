# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hmac
from urllib.parse import quote, urlencode

from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.pairing_offer import PairingOffer
from vibey.domain.engine.models.pairing_refused import PairingRefused
from vibey.domain.engine.services.interfaces.hub_pairing_policy_interface import (
    HubPairingPolicyInterface,
)


class HubPairingPolicy(HubPairingPolicyInterface):
    """The rules for offering, claiming and signing. Pure.

    Declared by `interfaces/hub_pairing_interface.py::HubPairingPolicyInterface`."""

    def offer(self, digits: str, scopes: frozenset[HubScope], now: float) -> PairingOffer:
        """An offer of `scopes` under the code `digits`, good for `PAIRING_TTL_SECONDS`.
        Refuses a code that is not `CODE_DIGITS` decimal digits, and an empty grant: a
        device paired with nothing would hold a key that opens nothing, which is a key
        someone will later widen without a new pairing."""
        from vibey.domain.engine.services.hub_pairing_support import HubPairingSupport

        if (
            len(digits) != HubPairingSupport.CODE_DIGITS
            or not digits.isascii()
            or not digits.isdigit()
        ):
            raise PairingRefused(
                f"a pairing code is {HubPairingSupport.CODE_DIGITS} decimal digits"
            )
        if not scopes:
            raise PairingRefused("a pairing must grant at least one scope")
        return PairingOffer(
            code=digits, scopes=scopes, expires_at=now + HubPairingSupport.PAIRING_TTL_SECONDS
        )

    def claims(self, offer: PairingOffer, code: str, now: float) -> bool:
        """True when `code` is the offer's and the offer has not expired. Compared in
        constant time, so a guesser learns nothing from how long a refusal takes."""
        return now < offer.expires_at and hmac.compare_digest(offer.code.encode(), code.encode())

    def fresh(self, timestamp: float, now: float) -> bool:
        """True when a signed request's `timestamp` is within the window of `now`."""
        from vibey.domain.engine.services.hub_pairing_support import HubPairingSupport

        return abs(now - timestamp) <= HubPairingSupport.SIGNATURE_WINDOW_SECONDS

    def canonical(
        self,
        *,
        device_id: str,
        method: str,
        path: str,
        query: str,
        timestamp: str,
        nonce: str,
        body_sha256: str,
    ) -> bytes:
        """The bytes a device signs: one field per line, the method upper-cased. A field
        cannot carry a newline, so no two different requests share a canonical form."""
        fields = (device_id, method.upper(), path, query, timestamp, nonce, body_sha256)
        if any("\n" in field for field in fields):
            raise ValueError("a signed field cannot contain a newline")
        return "\n".join(fields).encode()

    def uri(self, *, host: str, port: int, fingerprint: str, code: str) -> str:
        """The pairing URI the QR code shows: where the hub is, the SHA-256 fingerprint of
        its certificate, the code, and the API version."""
        from vibey.domain.engine.services.hub_pairing_support import HubPairingSupport

        query = urlencode({"fp": fingerprint, "code": code, "v": "1"})
        shown = f"[{host}]" if ":" in host else host
        return f"{HubPairingSupport.PAIRING_SCHEME}://{quote(shown, safe=':[]')}:{port}?{query}"

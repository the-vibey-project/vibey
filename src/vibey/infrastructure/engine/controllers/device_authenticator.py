# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from collections.abc import Callable

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.domain.engine.services.hub_pairing_support import HubPairingSupport
from vibey.domain.engine.services.interfaces.hub_pairing_policy_interface import (
    HubPairingPolicyInterface,
)
from vibey.infrastructure.bootstrap.services.hmac import Hmac
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.interfaces.device_authenticator_interface import (
    DeviceAuthenticatorInterface,
)
from vibey.infrastructure.engine.models.devices import Devices
from vibey.infrastructure.engine.services.interfaces.device_registry_interface import (
    DeviceRegistryInterface,
)


class DeviceAuthenticator(DeviceAuthenticatorInterface):
    """Admits a request a paired device signed, and names the device's principal.

    Declared by `interfaces/authenticator_interface.py::HubAuthenticatorInterface`."""

    def __init__(
        self,
        registry: DeviceRegistryInterface,
        *,
        clock: Callable[[], float],
        policy: HubPairingPolicyInterface = HubPairingSupport.hub_pairing(),
        max_nonces: int = Devices.MAX_NONCES,
    ) -> None:
        self._registry = registry
        self._clock = clock
        self._policy = policy
        self._max_nonces = max_nonces
        self._seen: dict[tuple[str, str], float] = {}

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        device_id, stamp, nonce, signature = (request.headers.get(h, "") for h in Devices.HEADERS)
        if not (device_id and stamp and nonce and signature):
            return None
        now = self._clock()
        try:
            timestamp = float(stamp)
            canonical = self._policy.canonical(
                device_id=device_id,
                method=request.method,
                path=request.path,
                query=request.query,
                timestamp=stamp,
                nonce=nonce,
                body_sha256=hashlib.sha256(request.body).hexdigest(),
            )
        except ValueError:
            return None
        if not self._policy.fresh(timestamp, now):
            return None
        device = self._registry.get(device_id)
        # vibey_bootstrap's constant-time HMAC-SHA256 verify (the dogfood rule).
        if device is None or not Hmac.verify_hmac_signature(device.key, canonical, signature):
            return None
        if not self._remember(device_id, nonce, now):
            return None
        return HubPrincipal(name=f"{Devices.DEVICE_PREFIX}{device.device_id}", scopes=device.scopes)

    def _remember(self, device_id: str, nonce: str, now: float) -> bool:
        """Records the nonce; False when it was seen, or when the memory is full."""
        horizon = now - 2 * HubPairingSupport.SIGNATURE_WINDOW_SECONDS
        for key in [k for k, at in self._seen.items() if at < horizon]:
            del self._seen[key]
        key = (device_id, nonce)
        if key in self._seen or len(self._seen) >= self._max_nonces:
            return False
        self._seen[key] = now
        return True

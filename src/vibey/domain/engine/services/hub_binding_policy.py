# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import ipaddress

from vibey.domain.engine.models.exposure import Exposure
from vibey.domain.engine.models.undeclared_exposure import UndeclaredExposure
from vibey.domain.engine.services.interfaces.hub_binding_policy_interface import (
    HubBindingPolicyInterface,
)


class HubBindingPolicy(HubBindingPolicyInterface):
    """Decides the bind address and the `Host` names a request may use. Pure.

    Declared by `interfaces/hub_binding_interface.py::HubBindingPolicyInterface`."""

    def is_loopback(self, host: str) -> bool:
        """True for `localhost` and every address in 127.0.0.0/8 or ::1."""
        if host == "localhost":
            return True
        try:
            return ipaddress.ip_address(host.strip("[]")).is_loopback
        except ValueError:
            return False

    def resolve(self, requested: str | None, *, lan_declared: bool) -> str:
        """The address to bind: loopback when none is asked for; `requested` when it is
        loopback or the LAN is declared. Raises `UndeclaredExposure` otherwise."""
        from vibey.domain.engine.services.hub_binding import HubBinding

        if requested is None:
            return HubBinding.LOOPBACK_DEFAULT
        if self.is_loopback(requested) or lan_declared:
            return requested
        raise UndeclaredExposure(
            f"refusing to listen on {requested}: it is not loopback, and vibey.toml does "
            "not declare [hub] lan = true"
        )

    def exposure(self, bound: str, *, lan_declared: bool) -> Exposure:
        """What a hub bound to `bound` exposes, given the declaration."""
        if self.is_loopback(bound):
            return Exposure.LOOPBACK
        return Exposure.DECLARED_LAN if lan_declared else Exposure.UNDECLARED

    def allowed_hosts(self, port: int, names: frozenset[str]) -> frozenset[str]:
        """Every `Host` value the hub answers: each loopback name and each of `names`,
        with and without `:port`. IPv6 literals appear bracketed, as `Host` carries them."""
        from vibey.domain.engine.services.hub_binding import HubBinding

        allowed: set[str] = set()
        for name in HubBinding.LOOPBACK_NAMES | names:
            shown = f"[{name}]" if ":" in name and not name.startswith("[") else name
            allowed.update({shown.lower(), f"{shown.lower()}:{port}"})
        return frozenset(allowed)

    def admits(self, host_header: str | None, allowed: frozenset[str]) -> bool:
        """True only when `host_header` is present and one of `allowed`."""
        return host_header is not None and host_header.strip().lower() in allowed

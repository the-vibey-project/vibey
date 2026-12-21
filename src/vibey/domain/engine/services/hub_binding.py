# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.hub_binding_interface import HubBindingInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.hub_binding_policy import HubBindingPolicy


class HubBinding(HubBindingInterface):
    """Where the hub may listen, and which names a request may reach it by.

    The hub listens on the loopback interface unless the host's `vibey.toml` declares
    `[hub] lan = true` (ADR-0067, sub-doctrine 12.c): a network surface is a decision written
    down in the repository, never a flag somebody typed once. `HubBindingPolicy.resolve` turns
    the address asked for into the address to bind, and refuses a non-loopback address the
    configuration does not declare. `exposure` is the same rule read the other way, for
    `vibey doctor`: given where a running hub is bound, is that exposure declared?

    `admits` is the DNS-rebinding defence. A browser page on another origin can make a name
    it controls resolve to 127.0.0.1 and then send requests carrying that name in `Host`. The
    hub answers only a `Host` it expects -- its own loopback names and port, or the names the
    host declared -- so such a request is refused before any route runs.

    Pure: the standard library's `ipaddress` only.
    """

    LOOPBACK_DEFAULT: Final = "127.0.0.1"

    """The address bound when none is asked for."""

    LOOPBACK_NAMES: Final[frozenset[str]] = frozenset({"localhost", "127.0.0.1", "::1"})

    """The loopback names a `Host` header may carry, before the port."""

    @classmethod
    @functools.cache
    def hub_binding(cls) -> HubBindingPolicy:
        from vibey.domain.engine.services.hub_binding_policy import HubBindingPolicy

        return HubBindingPolicy()

    """The policy `vibey serve` and `vibey doctor` both read. Stateless, so one instance serves."""

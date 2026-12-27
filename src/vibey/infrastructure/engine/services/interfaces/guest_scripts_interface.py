# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GuestScripts` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class GuestScriptsInterface(Protocol):
    @staticmethod
    def provision(proxy_host: str, proxy_port: int) -> str:
        """The first-boot script for a guest whose only way out is `proxy_host:proxy_port`."""
        ...

    @staticmethod
    def proxy_reachable(proxy_host: str, proxy_port: int) -> str:
        """Exit 0 when the gate answers a TCP connect: the session can do its work."""
        ...

    @staticmethod
    def no_direct_egress() -> str:
        """Exit 0 when a direct connection to a public address is refused."""
        ...

    @staticmethod
    def no_name_resolution() -> str:
        """Exit 0 when the guest cannot resolve a public name: a resolver on loopback (the distribution's stub) would forward a query upstream as another user, which is a way out that carries data in the names."""
        ...

    @staticmethod
    def cannot_sudo() -> str:
        """Exit 0 when the session's user cannot become root."""
        ...

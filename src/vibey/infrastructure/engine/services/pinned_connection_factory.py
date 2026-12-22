# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import http.client
import socket

from vibey.infrastructure.engine.services.interfaces.pinned_connection_factory_interface import (
    PinnedConnectionFactoryInterface,
)


class PinnedConnectionFactory(PinnedConnectionFactoryInterface):
    """Connections whose socket goes to the validated address, closing the gap between
    checking a name and connecting to it. An https connection still verifies `host`."""

    def connection(
        self, scheme: str, host: str, port: int, ip: str, timeout: float
    ) -> http.client.HTTPConnection:
        base = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
        return self._pinned_class(base, ip)(host, port, timeout=timeout)

    @staticmethod
    def _pinned_class(
        base: type[http.client.HTTPConnection], ip: str
    ) -> type[http.client.HTTPConnection]:
        """Build a subclass whose socket always connects to ``ip``, not the hostname.

        ``base.__init__`` still stores the original hostname in ``self.host``,
        which becomes the TLS SNI / ``Host`` header; the DNS bypass lives in
        ``_create_connection``.
        """

        def _create(
            address: tuple[str, int],
            timeout: float | None,
            socket_options: object = None,
            source_address: tuple[str, int] | None = None,
        ) -> socket.socket:
            _ = address[0]
            return socket.create_connection(
                (ip, address[1]),
                timeout=timeout,
                source_address=source_address,
            )

        # mypy: base is a type parameter here, but the dynamic subclass confuses
        # the checker.  The cast makes the intent explicit and quiets the
        # "Variable base is not valid as a type" error.
        class _PinnedConnection(base):  # type: ignore[misc,valid-type]
            def __init__(self, *args: object, **kwargs: object) -> None:
                super().__init__(*args, **kwargs)
                self._create_connection = _create

        return _PinnedConnection

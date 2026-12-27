# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The real SMTP connector dials the address it is given."""

import socket

import pytest

from vibey.infrastructure.engine.services.stdlib_smtp_connector import StdlibSmtpConnector


@pytest.mark.parametrize("method", ["plain", "implicit_tls"])
def test_a_refused_port_is_reported_as_an_os_error(method: str) -> None:
    with socket.socket() as bound:
        bound.bind(("127.0.0.1", 0))  # bound and never listening: the port refuses
        port = bound.getsockname()[1]
        connect = getattr(StdlibSmtpConnector(), method)

        with pytest.raises(OSError):
            connect("127.0.0.1", port, timeout=1.0)

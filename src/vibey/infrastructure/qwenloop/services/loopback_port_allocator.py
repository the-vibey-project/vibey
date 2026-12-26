# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A free port on 127.0.0.1, as the operating system hands one out."""

import socket

from vibey.infrastructure.qwenloop.services.interfaces.loopback_port_allocator_interface import (
    LoopbackPortAllocatorInterface,
)


class LoopbackPortAllocator(LoopbackPortAllocatorInterface):
    def free_port(self) -> int:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

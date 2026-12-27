# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.local_service_install_result_like_interface import (
        LocalServiceInstallResultLikeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.local_service_status_like_interface import (
        LocalServiceStatusLikeInterface,
    )


@runtime_checkable
class LocalServiceLikeInterface(Protocol):
    def status(self) -> LocalServiceStatusLikeInterface:
        """What is installed and whether it is ready; runs nothing that changes the host."""
        ...

    def install(self) -> LocalServiceInstallResultLikeInterface:
        """Install and start the service."""
        ...

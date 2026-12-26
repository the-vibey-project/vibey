# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Wires the surface lanes: the transport choice, the lane client, and the lane hosts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
    from vibey.bootstrap.engine.services.interfaces.surface_lane_resources_interface import (
        SurfaceLaneResourcesInterface,
    )
    from vibey.domain.engine.models.surface_name import SurfaceName
    from vibey.infrastructure.engine.models.selected_surfaces import SelectedSurfaces
    from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
        SurfaceCallerScopeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_host_interface import (
        SurfaceLaneHostInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_requeuer_interface import (
        SurfaceRequeuerInterface,
    )


@runtime_checkable
class SurfaceCompositionInterface(Protocol):
    @property
    def caller(self) -> SurfaceCallerScopeInterface:
        """Who the calls made through the lane client are made for."""
        ...

    def lane_client(self) -> SurfaceLaneClientInterface:
        """The one client of this process; raises without an AMQP URL."""
        ...

    def select(self, bus: BusPortInterface) -> SelectedSurfaces:
        """Each surface's port, direct or queued as `[surfaces] transport` says."""
        ...

    def host(
        self, surface: SurfaceName, resources: SurfaceLaneResourcesInterface
    ) -> SurfaceLaneHostInterface:
        """The lane of one surface, on its own broker connection and lease."""
        ...

    def requeuer(self, resources: SurfaceLaneResourcesInterface) -> SurfaceRequeuerInterface:
        """What grants a parked operation; raises without an AMQP URL."""
        ...

    async def aclose(self) -> None:
        """Close everything this composition opened; safe to call again."""
        ...

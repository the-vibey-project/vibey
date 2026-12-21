# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.acp_agent_interface import AcpAgentInterface
    from vibey.application.engine.services.interfaces.bootstrap_lock_interface import (
        BootstrapLockInterface,
    )
    from vibey.application.engine.services.interfaces.client_channel_interface import (
        ClientChannelInterface,
    )
    from vibey.application.engine.services.interfaces.doctor_probe_interface import (
        DoctorProbeInterface,
    )
    from vibey.application.engine.services.interfaces.host_connector_interface import (
        HostConnectorInterface,
    )
    from vibey.application.engine.services.interfaces.postgres_installer_interface import (
        PostgresInstallerInterface,
    )
    from vibey.application.engine.services.interfaces.searxng_provisioner_interface import (
        SearxngProvisionerInterface,
    )
    from vibey.application.engine.services.interfaces.service_loader_interface import (
        ServiceLoaderInterface,
    )
    from vibey.application.engine.services.interfaces.service_units_interface import (
        ServiceUnitsInterface,
    )


class AcpAgentBuilderInterface(Protocol):
    """Composes the ACP agent for one process: the shape of `bootstrap.build_acp_agent`."""

    def __call__(
        self,
        *,
        settings: Any,
        channel: ClientChannelInterface,
        doctor_probes: Sequence[DoctorProbeInterface],
        connector: HostConnectorInterface | None,
        postgres: PostgresInstallerInterface | None,
        lock: BootstrapLockInterface | None,
        units: ServiceUnitsInterface | None,
        loader: ServiceLoaderInterface | None,
        searxng: SearxngProvisionerInterface | None,
    ) -> AcpAgentInterface: ...

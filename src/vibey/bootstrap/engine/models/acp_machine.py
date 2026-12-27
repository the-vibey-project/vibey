# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.services.interfaces.bootstrap_lock_interface import (
    BootstrapLockInterface,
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


@dataclass(frozen=True, slots=True)
class AcpMachine:
    """What `vibey acp`'s bootstrap may change on this computer, once its grant allows it: the
    clients' MCP registrations, a PostgreSQL install, the user-level hub and worker units and the
    service manager that loads them (ADR-0101), and the one lock per user that keeps a second
    editor window from doing any of it at the same time. A value type (ADR-0016 exempts it)."""

    connector: HostConnectorInterface
    postgres: PostgresInstallerInterface
    lock: BootstrapLockInterface
    units: ServiceUnitsInterface | None = None
    loader: ServiceLoaderInterface | None = None
    searxng: SearxngProvisionerInterface | None = None
    """The local SearXNG vibey installs and runs (ADR-0102), in the user's configuration folder."""

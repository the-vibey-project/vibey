# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of composing the test harness, which the CLI and the plugin receive through a
factory. Interfaces declare; they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.domain.engine.services.interfaces.test_reuse_policy_interface import (
        TestReusePolicyInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.environment_probe_interface import (
        EnvironmentProbeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.harness_client_interface import (
        HarnessClientInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.harness_instance_interface import (
        HarnessInstanceInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
        MachineLockInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.reuse_fast_path_interface import (
        ReuseFastPathInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.test_harness_names_interface import (
        TestHarnessNamesInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.test_harness_request_builder_interface import (
        TestHarnessRequestBuilderInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
        TestHarnessRunStoreInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.test_harness_service_interface import (
        TestHarnessServiceInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
        TestHarnessSettingsInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.test_harness_topology_interface import (
        TestHarnessTopologyInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.working_tree_digest_interface import (
        WorkingTreeDigestInterface,
    )


@runtime_checkable
class HarnessCompositionInterface(Protocol):
    """Every piece of the harness, built once each, so that no caller wires anything."""

    @property
    def settings(self) -> TestHarnessSettingsInterface: ...

    @property
    def clock(self) -> ClockInterface: ...

    @property
    def config_path(self) -> Path | None: ...

    @property
    def requester(self) -> str: ...

    @property
    def announcement(self) -> str | None:
        """What to tell the requester about the backend chosen, or None."""
        ...

    def store(self) -> TestHarnessRunStoreInterface: ...

    def lock(self) -> MachineLockInterface: ...

    def digest(self) -> WorkingTreeDigestInterface: ...

    def probe(self) -> EnvironmentProbeInterface: ...

    def reuse(self) -> TestReusePolicyInterface: ...

    def builder(self) -> TestHarnessRequestBuilderInterface: ...

    def fast_path(self, backend: str = "local") -> ReuseFastPathInterface: ...

    def instance(self, backend: str = "local") -> HarnessInstanceInterface: ...

    def names(self) -> TestHarnessNamesInterface: ...

    def topology(self) -> TestHarnessTopologyInterface: ...

    async def client(self) -> HarnessClientInterface:
        """The requester for the backend resolved, kept once chosen."""
        ...

    def service(self) -> TestHarnessServiceInterface:
        """The service `vibey test-harness serve` runs; refused without a broker URL."""
        ...

    async def aclose(self) -> None:
        """Close whatever broker connection was opened."""
        ...

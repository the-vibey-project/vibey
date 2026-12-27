# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared `[deploy].target` picks the cloud adapter, never a flag (ADR-0042, 8.b)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import ClassVar

from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.domain.engine.models.unknown_cloud_target import UnknownCloudTarget
from vibey.infrastructure.engine.services.az_cli_client_adapter import AzCliClientAdapter
from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
    CloudClientSelectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.open_stack_cli_adapter import OpenStackCliAdapter


class CloudClientSelector(CloudClientSelectorInterface):
    """A target joins the map with its adapter (12.c). `executor` is what every adapter's
    commands go through; None leaves each adapter its own."""

    ADAPTERS: ClassVar[Mapping[str, type[AzCliClientAdapter] | type[OpenStackCliAdapter]]] = {
        "azure": AzCliClientAdapter,
        "openstack": OpenStackCliAdapter,
    }

    def __init__(
        self,
        *,
        executor: CommandExecutorInterface | None = None,
        adapters: Mapping[str, type[AzCliClientAdapter] | type[OpenStackCliAdapter]] | None = None,
    ) -> None:
        self._executor = executor
        self._adapters = dict(adapters if adapters is not None else self.ADAPTERS)

    def targets(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))

    def login_hint(self, target: str) -> str:
        return self._adapter_class(target).LOGIN_HINT

    async def select(self, target: str) -> CloudClientPortInterface | None:
        adapter = self._adapter_class(target)(executor=self._executor)
        return adapter if await adapter.preflight() else None

    def _adapter_class(self, target: str) -> type[AzCliClientAdapter] | type[OpenStackCliAdapter]:
        try:
            return self._adapters[target]
        except KeyError:
            raise UnknownCloudTarget(
                f"no cloud CLI adapter for [deploy].target {target!r}; "
                f"known: {', '.join(self.targets())}"
            ) from None

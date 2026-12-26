# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager, AbstractContextManager

    from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
        LocalStackFactoryInterface,
    )
    from vibey.bootstrap.engine.models.app_resources import AppResources
    from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
        SurfaceCompositionInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
        CloudClientSelectorInterface,
    )


@runtime_checkable
class CliCompositionInterface(Protocol):
    """What the CLI composes itself from, so a caller can hand it something else."""

    def open_app(self) -> AbstractAsyncContextManager[AppResources]:
        """The application's resources, for as long as the block is open."""
        ...

    @property
    def cloud_clients(self) -> CloudClientSelectorInterface:
        """What `vibey worker --cloud cli` asks for the declared target's CLI adapter."""
        ...

    @property
    def local_stack(self) -> LocalStackFactoryInterface:
        """What `vibey doctor` asks about this host's local stack."""
        ...

    @classmethod
    def default_local_stack(
        cls, factory: LocalStackFactoryInterface | None
    ) -> AbstractContextManager[None]:
        """The factory used by compositions given none, while the block is open."""
        ...

    def compose_surfaces(self) -> SurfaceCompositionInterface:
        """The surface lanes' wiring, from the resolved configuration and the environment."""
        ...

    @classmethod
    def bind(cls, ctx: Any) -> None:
        """Make the composition on `ctx` the current one until the invocation ends."""
        ...

    @classmethod
    def current(cls) -> Self:
        """The bound composition, or the production one."""
        ...

    @classmethod
    def composed(cls) -> AbstractAsyncContextManager[AppResources]:
        """`current().open_app()`: the default for a command built before any invocation."""
        ...

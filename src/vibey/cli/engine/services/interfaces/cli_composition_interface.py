# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from contextlib import AbstractAsyncContextManager, AbstractContextManager

    from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
        LocalStackFactoryInterface,
    )
    from vibey.bootstrap.engine.models.app_resources import AppResources
    from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
        SurfaceCompositionInterface,
    )
    from vibey.cli.engine.services.interfaces.runnable_app_interface import RunnableAppInterface
    from vibey.cli.engine.services.interfaces.sigterm_latch_interface import (
        SigtermLatchInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
        CloudClientSelectorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
        ExecutableLocatorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
        PostgresLocalServiceInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.sync_command_runner_interface import (
        SyncCommandRunnerInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
        UrlOpenerInterface,
    )


@runtime_checkable
class CliCompositionInterface(Protocol):
    """What the CLI composes itself from, so a caller can hand it something else."""

    def open_app(self) -> AbstractAsyncContextManager[AppResources]:
        """The application's resources, for as long as the block is open."""
        ...

    @property
    def local_http(self) -> UrlOpenerInterface:
        """What opens a request to the local model server."""
        ...

    @property
    def cloud_clients(self) -> CloudClientSelectorInterface:
        """What `vibey worker --cloud cli` asks for the declared target's CLI adapter."""
        ...

    @property
    def postgres_local(self) -> Callable[[], PostgresLocalServiceInterface]:
        """How `vibey install` and `vibey doctor` reach the local PostgreSQL."""
        ...

    @property
    def locator(self) -> ExecutableLocatorInterface:
        """Where `vibey doctor --cluster` finds the engines' programs."""
        ...

    @property
    def runner(self) -> SyncCommandRunnerInterface:
        """What runs `vibey doctor --sovereign-fit`'s probe."""
        ...

    @property
    def dashboard_app(self) -> Callable[..., RunnableAppInterface]:
        """The live screen of `vibey watch`."""
        ...

    @property
    def replay_app(self) -> Callable[..., RunnableAppInterface]:
        """The screen of `vibey watch --replay`."""
        ...

    @property
    def operator_runner(self) -> Callable[..., None]:
        """What `vibey operator` runs; `ImportError` when the extra is not installed."""
        ...

    @property
    def sleep(self) -> Callable[[float], Awaitable[None]]:
        """How `vibey worker --wait-for-project` waits."""
        ...

    @property
    def sigterm(self) -> SigtermLatchInterface:
        """The latch the worker reads for a SIGTERM that arrived while it booted."""
        ...

    @property
    def on_a_terminal(self) -> Callable[[], bool] | None:
        """Whether a person is at the terminal, when the caller answers that; else `watch`
        asks the real streams."""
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

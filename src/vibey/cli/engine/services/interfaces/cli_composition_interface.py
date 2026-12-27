# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator
    from contextlib import AbstractAsyncContextManager, AbstractContextManager

    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.services.interfaces.design_auto_accept_interface import (
        DesignAutoAcceptInterface,
    )
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.application.engine.services.interfaces.gate_auto_answer_sweep_interface import (
        GateAutoAnswerSweepInterface,
    )
    from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
        LocalStackFactoryInterface,
    )
    from vibey.bootstrap.engine.models.app_resources import AppResources
    from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
        SurfaceCompositionInterface,
    )
    from vibey.cli.engine.services.interfaces.host_health_doctor_interface import (
        HostHealthDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.llm_tooling_section_interface import (
        LlmToolingSectionInterface,
    )
    from vibey.cli.engine.services.interfaces.local_database_doctor_interface import (
        LocalDatabaseDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.loop_bus_doctor_interface import (
        LoopBusDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.runnable_app_interface import RunnableAppInterface
    from vibey.cli.engine.services.interfaces.sabbath_command_interface import (
        SabbathCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.sigterm_latch_interface import (
        SigtermLatchInterface,
    )
    from vibey.cli.engine.services.interfaces.supervisor_command_interface import (
        SupervisorCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.web_search_doctor_interface import (
        WebSearchDoctorInterface,
    )
    from vibey.domain.engine.models.log_plan import LogPlan
    from vibey.infrastructure.engine.services.interfaces.claude_loop_process_factory_interface import (
        ClaudeLoopProcessFactoryInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
        CloudClientSelectorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.cluster_preflight_interface import (
        ClusterPreflightInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
        DatabaseSecurityChecksInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
        ExecutableLocatorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.ollama_residency_interface import (
        OllamaResidencyInterface,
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
    from vibey.infrastructure.engine.services.interfaces.worker_stopper_interface import (
        WorkerStopperInterface,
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
    def llm_tooling(self) -> LlmToolingSectionInterface | None:
        """Doctor's LLM-tooling section. `None` for the CLI's own."""
        ...

    @property
    def web_search(self) -> WebSearchDoctorInterface | None:
        """Doctor's web-search lines. `None` for the CLI's own."""
        ...

    @property
    def cluster_preflight(self) -> Callable[..., ClusterPreflightInterface] | None:
        """What builds `vibey doctor --cluster`'s sweep. `None` for the CLI's own."""
        ...

    @property
    def cpu_count(self) -> Callable[[], int | None]:
        """How many processors `vibey worker` sizes its drive loops by."""
        ...

    @property
    def wire_follow(self) -> Callable[..., Iterator[Any]] | None:
        """What `vibey llm tail` follows the logs with. `None` for the CLI's own."""
        ...

    @property
    def engine_adapter(self) -> Callable[[EngineAdapterInterface], EngineAdapterInterface] | None:
        """What `doctor` and the worker probe and run in place of each engine adapter. `None` for the CLI's own."""
        ...

    @property
    def conformance(self) -> Callable[..., Awaitable[ConformanceReport]] | None:
        """What `vibey doctor --conformance` runs against an engine. `None` for the CLI's own."""
        ...

    @property
    def database_doctor(self) -> LocalDatabaseDoctorInterface | None:
        """Doctor's two database sections. `None` for the CLI's own."""
        ...

    @property
    def database_security(self) -> DatabaseSecurityChecksInterface | None:
        """What `vibey doctor --cluster` checks a reached database for. `None` for the
        CLI's own."""
        ...

    @property
    def supervisor(self) -> SupervisorCommandInterface | None:
        """Doctor's supervisor section. `None` for the CLI's own."""
        ...

    @property
    def host_health(self) -> HostHealthDoctorInterface | None:
        """Doctor's host-health section. `None` for the CLI's own."""
        ...

    @property
    def ollama_residency(self) -> OllamaResidencyInterface | None:
        """Doctor's line on what Ollama holds. `None` for the CLI's own."""
        ...

    @property
    def claude_processes(self) -> ClaudeLoopProcessFactoryInterface | None:
        """What builds the `claudeloop` DESIGN process. `None` for the CLI's own."""
        ...

    @property
    def sabbath(self) -> SabbathCommandInterface | None:
        """The gate the worker rests by. `None` for the CLI's own."""
        ...

    @property
    def loop_bus(self) -> LoopBusDoctorInterface | None:
        """The `loop-bus` section of doctor; None means this host's own."""
        ...

    @property
    def gate_auto_answer_sweep(self) -> Callable[..., GateAutoAnswerSweepInterface] | None:
        """What builds the worker's `--auto-answer` sweep. `None` for the CLI's own."""
        ...

    @property
    def design_auto_accept(self) -> Callable[..., DesignAutoAcceptInterface] | None:
        """What builds the worker's `--auto-accept-design` sweep. `None` for the CLI's own."""
        ...

    @property
    def worker_stopper(self) -> Callable[[], WorkerStopperInterface] | None:
        """What `vibey recover --stop-workers` stops workers with. `None` for the CLI's own."""
        ...

    @property
    def log_plan(self) -> Callable[..., LogPlan] | None:
        """How the verbosity flags become a logging plan. `None` for the CLI's own."""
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

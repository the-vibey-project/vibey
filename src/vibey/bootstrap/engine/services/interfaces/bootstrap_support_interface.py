# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BootstrapSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.application.engine.services.interfaces.acp_agent_interface import AcpAgentInterface
    from vibey.application.engine.services.interfaces.bootstrap_lock_interface import (
        BootstrapLockInterface,
    )
    from vibey.application.engine.services.interfaces.client_channel_interface import (
        ClientChannelInterface,
    )
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.application.engine.services.interfaces.design_provider_interface import (
        DesignProviderInterface,
    )
    from vibey.application.engine.services.interfaces.doctor_probe_interface import (
        DoctorProbeInterface,
    )
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.application.engine.services.interfaces.eternity_gate_interface import (
        EternityGateInterface,
    )
    from vibey.application.engine.services.interfaces.host_connector_interface import (
        HostConnectorInterface,
    )
    from vibey.application.engine.services.interfaces.input_store_interface import (
        InputStoreInterface,
    )
    from vibey.application.engine.services.interfaces.loop_capabilities_service_interface import (
        LoopCapabilitiesServiceInterface,
    )
    from vibey.application.engine.services.interfaces.loops_bundle_settings_interface import (
        LoopsBundleSettingsInterface,
    )
    from vibey.application.engine.services.interfaces.postgres_installer_interface import (
        PostgresInstallerInterface,
    )
    from vibey.application.engine.services.interfaces.run_inputs_service_interface import (
        RunInputsServiceInterface,
    )
    from vibey.application.engine.services.interfaces.run_inputs_settings_loader_interface import (
        RunInputsSettingsLoaderInterface,
    )
    from vibey.application.engine.services.interfaces.run_web_grants_interface import (
        RunWebGrantsInterface,
    )
    from vibey.application.engine.services.interfaces.sabbath_gate_interface import (
        SabbathGateInterface,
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
    from vibey.application.engine.services.interfaces.session_registry_sweep_interface import (
        SessionRegistrySweepInterface,
    )
    from vibey.application.engine.services.interfaces.visual_asset_evidence_interface import (
        VisualAssetEvidenceInterface,
    )
    from vibey.application.engine.services.interfaces.visual_inventory_producer_interface import (
        VisualInventoryProducerInterface,
    )
    from vibey.application.engine.services.interfaces.work_plan_producer_interface import (
        WorkPlanProducerInterface,
    )
    from vibey.application.engine.services.interfaces.worker_loop_interface import (
        WorkerLoopInterface,
    )
    from vibey.bootstrap.engine.models.acp_machine import AcpMachine
    from vibey.bootstrap.engine.models.app_resources import AppResources
    from vibey.bootstrap.engine.services.interfaces.engine_failover_seams_interface import (
        EngineFailoverSeamsInterface,
    )
    from vibey.bootstrap.engine.services.interfaces.service_mode_composition_interface import (
        ServiceModeCompositionInterface,
    )
    from vibey.bootstrap.engine.services.interfaces.worker_gate_seams_interface import (
        WorkerGateSeamsInterface,
    )
    from vibey.capabilities.runners.services.interfaces.capability_resolver_interface import (
        CapabilityResolverInterface,
    )
    from vibey.capabilities.runners.services.interfaces.sidecar_lock_interface import (
        SidecarLockInterface,
    )
    from vibey.domain.engine.models.deploy_config import DeployConfig
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.run_inputs_settings import RunInputsSettings
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.domain.engine.services.interfaces.input_store_location_interface import (
        InputStoreLocationInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.seaweed_fs_input_store_interface import (
        SeaweedFsInputStoreInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.container_runtime_interface import (
        ContainerRuntimeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.hub_gateway_interface import (
        HubGatewayInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.marketplace_store_interface import (
        MarketplaceStoreInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.searxng_serve_interface import (
        SearxngServeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.snapshot_pruner_interface import (
        SnapshotPrunerInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.toml_trusted_table_reader_interface import (
        TomlTrustedTableReaderInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.toml_trusted_table_writer_interface import (
        TomlTrustedTableWriterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.installed_distributions_interface import (
        InstalledDistributionsInterface,
    )


@runtime_checkable
class BootstrapSupportInterface(Protocol):
    @classmethod
    def worker_gate_seams(cls) -> WorkerGateSeamsInterface: ...

    @classmethod
    def engine_failover_seams(cls) -> EngineFailoverSeamsInterface: ...

    @staticmethod
    def build_design_worker(
        *,
        resources: AppResources,
        project: ProjectRecord,
        provider: DesignProviderInterface,
        owner: str,
    ) -> WorkerLoopInterface:
        """Compose the DESIGN-only worker around one provider."""
        ...

    @staticmethod
    def visual_asset_evidence(resources: AppResources) -> VisualAssetEvidenceInterface:
        """The visual-ready guard's asset evidence: the same stores the review jobs write."""
        ...

    @staticmethod
    def build_visual_worker(
        *,
        resources: AppResources,
        provider: VisualInventoryProducerInterface,
        owner: str,
        project: ProjectRecord | None = ...,
    ) -> WorkerLoopInterface: ...

    @staticmethod
    def lease_for_kind(kind: str) -> timedelta: ...

    @staticmethod
    def longest_engine_run_deadline(
        configs: Iterable[Mapping[str, object]], environ: Mapping[str, str] = ...
    ) -> timedelta:
        """The longest wall-clock limit any BUILD engine session can run to, across `configs`, the registered projects' stored configs (SP-LOOPS Phase 4, R10)."""
        ...

    @staticmethod
    def qwenloop_enabled(config: Mapping[str, object]) -> bool:
        """Return the resolved qwenloop feature switch for a project."""
        ...

    @staticmethod
    def build_full_worker(
        *,
        resources: AppResources,
        project: ProjectRecord,
        design_provider: DesignProviderInterface,
        visual_provider: VisualInventoryProducerInterface,
        decomposer: WorkPlanProducerInterface,
        owner: str,
        engine_adapters: Mapping[EngineId, EngineAdapterInterface] | None = ...,
        allow_list: frozenset[EngineId] | None = ...,
        azure_client: Any | None = ...,
        sabbath: SabbathGateInterface | None = ...,
        deploy: DeployConfig | None = ...,
        eternity: EternityGateInterface | None = ...,
    ) -> WorkerLoopInterface:
        """The full-phase dispatcher: every job kind vibey enqueues, routed."""
        ...

    @staticmethod
    def database_url() -> str:
        """The DSN, or an error -- never a guess."""
        ...

    @staticmethod
    def migrations_dir() -> Path:
        """The directory the schema's migrations ship in: package data under `vibey/infrastructure/engine/db/migrations/`, so a source checkout, the image and an installed wheel read the same files. Derived in one place, `MigrationCatalog`, because two copies of this answer would drift silently -- and one did: while it was `parents[2] / "migrations"` from this file, the wheel shipped no migrations at all."""
        ...

    @staticmethod
    def service_mode(
        resources: AppResources, *, owner: str
    ) -> ServiceModeCompositionInterface | None:
        """The service-mode composition, or None when engines are local processes. Service mode with no broker URL raises before any adapter is built."""
        ...

    @staticmethod
    def worker_engine_adapters(
        resources: AppResources,
        adapters: dict[EngineId, EngineAdapterInterface],
        *,
        owner: str,
    ) -> dict[EngineId, EngineAdapterInterface]:
        """The adapters this worker's engines are reached through: the given local processes, or in service mode one bus adapter per engine of the same pool."""
        ...

    @staticmethod
    def build_app(
        *, url: str | None = ..., config: VibeyConfig | None = ...
    ) -> AbstractAsyncContextManager[AppResources]: ...

    @staticmethod
    def acp_user_config() -> Path:
        """The user's own `vibey.toml`: in their configuration folder (`~/Library/Application Support/vibey` on macOS, `$XDG_CONFIG_HOME/vibey` elsewhere), the folder that already holds `supervisor.env`. What `vibey acp` may do outside the folder an editor opened -- load units, write client configs, install PostgreSQL -- is granted here, never by a project's file (ADR-0101)."""
        ...

    @staticmethod
    def running_vibey() -> str | None:
        """The running install's own `vibey` launcher, absolute: the console script beside this interpreter. None when there is none. A unit or a client config vibey writes on its own runs this, never a configured path or a PATH lookup (ADR-0101)."""
        ...

    @staticmethod
    def loops_bundle_settings() -> LoopsBundleSettingsInterface:
        """`[loops]`, read with the ADR-0101 trust rule over the on-disk table reader (SP-LOOPS). The person's path for `load` is `acp_user_config()`."""
        ...

    @staticmethod
    def run_inputs_settings_loader() -> RunInputsSettingsLoaderInterface:
        """`[inputs]`, read from the person's own file only over the on-disk table reader (SP-LOOPS Phase 3). The person's path for `load` is `acp_user_config()`."""
        ...

    @staticmethod
    def run_inputs_limits() -> RunInputsSettings:
        """`[inputs]` from the person's own `vibey.toml`, read when a BUILD run is given its inputs (so a change binds the next run, and a worker with no inputs to give reads nothing); a project's file is never heard on limits (fix round 1: R-B, R-H)."""
        ...

    @staticmethod
    def run_inputs_root() -> Path:
        """Where every project's run inputs are stored by default: `inputs/` in the person's own state folder, one folder per project id, never inside a checkout (SP-LOOPS Phase 3, fix round 1: R-A). `[inputs] store_dir` names another folder (ADR-0105)."""
        ...

    @staticmethod
    def run_inputs_location() -> InputStoreLocationInterface:
        """`[inputs] store` and its keys, from the person's own `vibey.toml` only (ADR-0105)."""
        ...

    @staticmethod
    def run_inputs_http_client(location: Any) -> Any:
        """The HTTP client a SeaweedFS input store speaks through: `[inputs] timeout_seconds`, no redirect followed and no proxy taken from the environment, so every request goes to the endpoint the person named (ADR-0105)."""
        ...

    @staticmethod
    def seaweedfs_input_store(
        location: Any,
        clock: ClockInterface | None = ...,
        *,
        client: Any | None = ...,
        environ: Mapping[str, str] | None = ...,
    ) -> SeaweedFsInputStoreInterface:
        """The SeaweedFS input store `location` names, signed by the family's one signer with the credentials read from the two environment variables `[inputs]` names (in `environ`, else this process's environment). A variable that is unset or empty is a `ConfigError` naming the variable, never a value. Composition only."""
        ...

    @staticmethod
    def run_inputs_store(resources: AppResources, location: Any = ...) -> InputStoreInterface:
        """The run input store `[inputs]` names (`location`, else `run_inputs_location()`): the hash-addressed store at `store_dir` or `run_inputs_root()`, or `seaweedfs_input_store`. The CLI and the worker both build their store here, so they cannot disagree about where inputs live (N7). Composition only."""
        ...

    @staticmethod
    def run_inputs_service(
        resources: AppResources, limits: Callable[[], RunInputsSettings], location: Any = ...
    ) -> RunInputsServiceInterface:
        """A project's run inputs (SP-LOOPS Phase 3): the store `run_inputs_store` composes, the one no-follow file adapter for the run folders, the project records, and the ledger adapter that records each add's digest, kind and size and says which inputs were added. Composition only."""
        ...

    @staticmethod
    def run_inputs_app(
        settings: RunInputsSettings,
    ) -> AbstractAsyncContextManager[RunInputsServiceInterface]:
        """`run_inputs_service` over a freshly opened app: what `vibey inputs` runs. Its store is the one `settings` names, the same file the limits came from."""
        ...

    @staticmethod
    def loops_table_reader() -> TomlTrustedTableReaderInterface:
        """The on-disk reader of one `vibey.toml` table, as `[loops]` commands read the person's own raw table before they change it (SP-LOOPS Task 7)."""
        ...

    @staticmethod
    def loops_table_writer() -> TomlTrustedTableWriterInterface:
        """The one writer of a `vibey.toml` table (comments outside it kept, 0600, atomic)."""
        ...

    @staticmethod
    def gate_log_dir(environ: Mapping[str, str] | None = ...) -> Path:
        """Where a failed gate's whole output is kept."""
        ...

    @staticmethod
    def loops_shipped_source(installed: InstalledDistributionsInterface | None = ...) -> str:
        """What the marketplace in the installed wheel is locked as: the installed release, `vibey-engine <version>` from the package metadata (this module's version when vibey runs from a tree with no metadata). An upgrade is a new source, so the shipped marketplace locks itself again; the same release with other content is a mismatch (SP-LOOPS Task 6)."""
        ...

    @staticmethod
    def loops_shipped_root() -> Path:
        """The folder the shipped marketplace is read and locked from."""
        ...

    @staticmethod
    def loops_marketplace_store(user_config: Path) -> MarketplaceStoreInterface:
        """The person's marketplace store, `<their configuration folder>/loops`: the lock, the fetched marketplaces and the run snapshots. `user_config` is `acp_user_config()`, never a project's file. git sources go through `GitMarketplaceFetcher`, absolute folders through `LocalMarketplaceCopier`; the shipped marketplace is `loops_shipped_root()`."""
        ...

    @staticmethod
    def loops_resolver(store: MarketplaceStoreInterface) -> CapabilityResolverInterface:
        """The resolver over `store`'s lock and snapshot folder, the shipped marketplace locked as `loops_shipped_source()`."""
        ...

    @staticmethod
    def loops_config_lock() -> SidecarLockInterface:
        """The file lock `vibey loops` holds beside the person's `vibey.toml` while it reads, changes and writes `[loops]` (`.vibey.toml.flock`, a bounded wait)."""
        ...

    @staticmethod
    def loops_snapshot_pruner() -> SnapshotPrunerInterface:
        """What `vibey loops snapshots prune` removes old run snapshots with, what a BUILD run's folder is removed with when it ends, and what a worker sweeps with as it starts."""
        ...

    @staticmethod
    def loop_capabilities_service(
        run_deadline: timedelta | None = ..., *, user_config: Path | None = ...
    ) -> LoopCapabilitiesServiceInterface:
        """A BUILD run's capability snapshot (SP-LOOPS Phase 4, Task 8): the person's own `[loops]` (`user_config`, else `acp_user_config()`), the store beside it, the resolver over that store's lock and snapshot folder, the document store, the pruner, and the `vibey-web` connector a run holding a web grant is given, which runs the `vibey` beside this interpreter (`VibeyCommand`, SP-LOOPS Phase 6). `run_deadline` is the engine run deadline the sweep must outlast (R10); without one, the deadline a project with no `[engines]` gets (`VIBEY_ENGINE_MAX_RUN_MINUTES`, else 240 minutes). Building it reads nothing but where the `vibey` launcher is; each run reads `[loops]` and the lock afresh, so a change binds the next run. Composition only."""
        ...

    @staticmethod
    def run_web_grants(
        run_deadline: timedelta, *, state_dir: Path | None = ...
    ) -> RunWebGrantsInterface:
        """Each BUILD run's web access (SP-LOOPS Phase 6, Task 5): the hub running on this computer, found in `state_dir` -- else the person's own `[hub] state_dir`, read from `acp_user_config()` as `vibey hub start` writes it there -- the way every client finds it, and the run's own web-only principal, minted into that folder's session registry with a token file in the run's own folder, expiring at `run_deadline` plus the margin (R4). Building it reads `[hub]` once and touches nothing else. Composition only."""
        ...

    @staticmethod
    def session_registry_sweep(*, state_dir: Path | None = ...) -> SessionRegistrySweepInterface:
        """The sweep of the session principals a crashed or killed worker never revoked (SP-LOOPS Phase 6, Task 7; R4): the registry in `state_dir` -- else the person's own `[hub] state_dir`, where `run_web_grants` mints them -- judged by the wall clock both mint and hub use. Building it reads `[hub]` once and touches nothing else. Composition only."""
        ...

    @staticmethod
    def acp_state_dir(config_path: Path) -> Path:
        """Where `vibey acp` keeps its connect marker and setup lock: the hub's state directory (`[hub] state_dir` in the user's own `vibey.toml`), or its default when `[hub]` cannot be read -- the bootstrap still has a place for them, and the doctor says what is wrong."""
        ...

    @staticmethod
    def acp_machine(settings: Any, *, user_config: Path, launcher: str | None = ...) -> AcpMachine:
        """The real `AcpMachine`, under `acp_state_dir(user_config)`. Building it touches nothing; only the bootstrap's steps do. PostgreSQL's read-only checks are bounded by `[acp] bootstrap_timeout_seconds`, each install command by `[acp] install_timeout_seconds`. The service manager is this platform's (launchd on macOS, `systemd --user` elsewhere), asked through `ServiceManagerRunner`, each command bounded by `bootstrap_timeout_seconds`."""
        ...

    @staticmethod
    def searxng_stopped(
        units: ServiceUnitsInterface | None, searxng: SearxngProvisionerInterface | None, label: str
    ) -> bool:
        """Whether `label` is vibey's SearXNG unit and the person stopped it for good (`vibey acp unload`): the keep-alive then lets go of it (ADR-0102)."""
        ...

    @staticmethod
    def searxng_runtime(settings: Any) -> ContainerRuntimeInterface:
        """podman, else docker from vibey's trusted folders, driven through the ACP process-group runner with `CONTAINER_VARIABLES` only (never a `DOCKER_HOST`): a pull bounded by `[acp] install_timeout_seconds`, every other command by `bootstrap_timeout_seconds` (ADR-0102)."""
        ...

    @staticmethod
    def searxng_serve(
        settings: Any, *, user_config: Path, unit: str | None = ...
    ) -> SearxngServeInterface:
        """What the SearXNG unit runs: the person's record and settings, the runtime vibey finds, and the label `[supervisor] label_prefix` gives it in their own `vibey.toml` (ADR-0102); `unit` is the label the unit says it was loaded under. Building it touches nothing."""
        ...

    @staticmethod
    def build_acp_agent(
        *,
        settings: Any,
        channel: ClientChannelInterface,
        gateway: HubGatewayInterface | None = ...,
        doctor_probes: Sequence[DoctorProbeInterface] = ...,
        connector: HostConnectorInterface | None = ...,
        postgres: PostgresInstallerInterface | None = ...,
        lock: BootstrapLockInterface | None = ...,
        units: ServiceUnitsInterface | None = ...,
        loader: ServiceLoaderInterface | None = ...,
        searxng: SearxngProvisionerInterface | None = ...,
        fold_case: Callable[[str], bool] = ...,
    ) -> AcpAgentInterface:
        """Compose the ACP agent `vibey acp` serves (SP-ACP)."""
        ...

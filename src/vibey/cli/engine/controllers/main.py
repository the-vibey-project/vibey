# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
import json
import os
import platform
import signal
import subprocess  # nosec B404 - fixed argv, never shell=True
import sys
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, NoReturn, cast
from uuid import UUID

import typer

from vibey.application.engine.contracts.doctor_result import DoctorResult
from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.services.deployment_control_requests import (
    DeploymentControlRequests,
)
from vibey.application.engine.services.design_acceptance_service import DesignAcceptanceService
from vibey.application.engine.services.design_auto_accept import DesignAutoAccept
from vibey.application.engine.services.doctor_checks import DoctorChecks
from vibey.application.engine.services.gate_auto_answer_sweep import GateAutoAnswerSweep
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.design_auto_accept_interface import (
    DesignAutoAcceptInterface,
)
from vibey.application.engine.services.interfaces.design_provider_interface import (
    DesignProviderInterface,
)
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.gate_auto_answer_sweep_interface import (
    GateAutoAnswerSweepInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.loop_capabilities_service_interface import (
    LoopCapabilitiesServiceInterface,
)
from vibey.application.engine.services.interfaces.project_reader_interface import (
    ProjectReaderInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.session_registry_sweep_interface import (
    SessionRegistrySweepInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_producer_interface import (
    VisualInventoryProducerInterface,
)
from vibey.application.engine.services.measurement_ticker import MeasurementTicker
from vibey.application.engine.services.project_kickoff import ProjectKickoff
from vibey.application.engine.services.visual_acceptance_service import VisualAcceptanceService
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.controllers.interfaces.main_interface import MainInterface
from vibey.cli.engine.models.direct_start import DirectStart
from vibey.cli.engine.services.abandon import Abandon
from vibey.cli.engine.services.acp_command import AcpCommand
from vibey.cli.engine.services.budget_support import BudgetSupport
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.command_examples import CommandExamples
from vibey.cli.engine.services.config_support import ConfigSupport
from vibey.cli.engine.services.connect_command import ConnectCommand
from vibey.cli.engine.services.corpus_command import CorpusCommand
from vibey.cli.engine.services.cost import Cost
from vibey.cli.engine.services.deploy_plan_presenter import DeployPlanPresenter
from vibey.cli.engine.services.design_auto_accept_support import DesignAutoAcceptSupport
from vibey.cli.engine.services.design_skip_command import DesignSkipCommand
from vibey.cli.engine.services.direct_start_reader import DirectStartReader
from vibey.cli.engine.services.doctor_format import DoctorFormat
from vibey.cli.engine.services.doctor_probes import DoctorProbes
from vibey.cli.engine.services.driver import Driver
from vibey.cli.engine.services.engines import Engines
from vibey.cli.engine.services.error_explainer import ErrorExplainer
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.eternity_command import EternityCommand
from vibey.cli.engine.services.gate_auto_answer import GateAutoAnswer
from vibey.cli.engine.services.gate_notices_support import GateNoticesSupport
from vibey.cli.engine.services.gates import Gates
from vibey.cli.engine.services.harness_dead_letters_command import HarnessDeadLettersCommand
from vibey.cli.engine.services.harness_requeue_command import HarnessRequeueCommand
from vibey.cli.engine.services.harness_serve_command import HarnessServeCommand
from vibey.cli.engine.services.harness_status_command import HarnessStatusCommand
from vibey.cli.engine.services.help_layout import HelpLayout
from vibey.cli.engine.services.host_health_doctor import HostHealthDoctor
from vibey.cli.engine.services.hub_engine import HubEngine
from vibey.cli.engine.services.hub_pair import HubPair
from vibey.cli.engine.services.inputs_commands import InputsCommands
from vibey.cli.engine.services.install_command import InstallCommand
from vibey.cli.engine.services.interfaces.doctor_output_interface import DoctorOutputInterface
from vibey.cli.engine.services.interfaces.sabbath_command_interface import (
    SabbathCommandInterface,
)
from vibey.cli.engine.services.interfaces.up_command_interface import UpCommandInterface
from vibey.cli.engine.services.isolation_doctor import IsolationDoctor
from vibey.cli.engine.services.json_doctor_output import JsonDoctorOutput
from vibey.cli.engine.services.ledger_forge_capture_support import LedgerForgeCaptureSupport
from vibey.cli.engine.services.ledger_publication_support import LedgerPublicationSupport
from vibey.cli.engine.services.ledger_search_support import LedgerSearchSupport
from vibey.cli.engine.services.ledger_storage_support import LedgerStorageSupport
from vibey.cli.engine.services.llm import Llm
from vibey.cli.engine.services.llm_tooling_section import LlmToolingSection
from vibey.cli.engine.services.local_install_command import LocalInstallCommand
from vibey.cli.engine.services.local_stack_doctor import LocalStackDoctor
from vibey.cli.engine.services.loop_bus_doctor import LoopBusDoctor
from vibey.cli.engine.services.loop_support import LoopSupport
from vibey.cli.engine.services.loop_up_step import LoopUpStep
from vibey.cli.engine.services.loops import Loops
from vibey.cli.engine.services.loops_bundle import LoopsBundle
from vibey.cli.engine.services.mcp import Mcp
from vibey.cli.engine.services.measure_support import MeasureSupport
from vibey.cli.engine.services.models import Models
from vibey.cli.engine.services.plan_command import PlanCommand
from vibey.cli.engine.services.projects import Projects
from vibey.cli.engine.services.queue_support import QueueSupport
from vibey.cli.engine.services.recover import Recover
from vibey.cli.engine.services.retry_command import RetryCommand
from vibey.cli.engine.services.run_inputs_doctor import RunInputsDoctor
from vibey.cli.engine.services.sabbath import Sabbath
from vibey.cli.engine.services.searxng_command import SearxngCommand
from vibey.cli.engine.services.serve import Serve
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.cli.engine.services.state_command import StateCommand
from vibey.cli.engine.services.status_presenter import StatusPresenter
from vibey.cli.engine.services.supervisor_command import SupervisorCommand
from vibey.cli.engine.services.surface_support import SurfaceSupport
from vibey.cli.engine.services.text_doctor_output import TextDoctorOutput
from vibey.cli.engine.services.ultra_command import UltraCommand
from vibey.cli.engine.services.up_command import UpCommand
from vibey.cli.engine.services.version_report import VersionReport
from vibey.cli.engine.services.web import Web
from vibey.cli.engine.services.web_search_doctor import WebSearchDoctor
from vibey.cli.engine.services.workflows_command import WorkflowsCommand
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.constraint import Constraint
from vibey.domain.engine.models.constraint_kind import ConstraintKind
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.default_scope import DefaultScope
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.intake_source import IntakeSource
from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind
from vibey.domain.engine.models.invalid_answer import InvalidAnswer
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.non_functional_requirement import NonFunctionalRequirement
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.unknown_provider import UnknownProvider
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.engine_plan import EnginePlan
from vibey.domain.engine.services.engine_verbosity import EngineVerbosity
from vibey.domain.engine.services.gate_auto_answer_policy import GateAutoAnswerPolicy
from vibey.domain.engine.services.ledger import LedgerEventKind
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.domain.engine.services.remote_command import RemoteCommand
from vibey.domain.engine.services.research_gap import ResearchGap
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.ollama_pull import OllamaPull
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
from vibey.infrastructure.engine.models.web_search_settings import WebSearchSettings
from vibey.infrastructure.engine.repositories.file_deployment_state_repository import (
    FileDeploymentStateRepository,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.postgres_reachability import PostgresReachability
from vibey.infrastructure.engine.services.claude_loop_design_provider import (
    ClaudeLoopDesignProvider,
)
from vibey.infrastructure.engine.services.claude_loop_process_factory import (
    ClaudeLoopProcessFactory,
)
from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.engine_container_launcher import EngineContainerLauncher
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.engine_logging import EngineLogging
from vibey.infrastructure.engine.services.gptossloop_design_provider import GptossloopDesignProvider
from vibey.infrastructure.engine.services.gptossloop_visual_provider import GptossloopVisualProvider
from vibey.infrastructure.engine.services.interfaces.bounded_claude_loop_interface import (
    BoundedClaudeLoopInterface,
)
from vibey.infrastructure.engine.services.interfaces.claude_loop_process_factory_interface import (
    ClaudeLoopProcessFactoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.model_turn_recorder_interface import (
    ModelTurnRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_chat_client_interface import (
    OllamaChatClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_transport_interface import (
    OllamaTransportInterface,
)
from vibey.infrastructure.engine.services.ledger_model_turn_recorder import (
    LedgerModelTurnRecorder,
)
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings
from vibey.infrastructure.engine.services.local_engines import LocalEngines
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.measuring_ollama_transport import (
    MeasuringOllamaTransport,
)
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient
from vibey.infrastructure.engine.services.ollama_residency_sampler import OllamaResidencySampler
from vibey.infrastructure.engine.services.postgres import Postgres
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService
from vibey.infrastructure.engine.services.process_caller import ProcessCaller
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport
from vibey.infrastructure.engine.services.vm_engine_launcher import VmEngineLauncher
from vibey.infrastructure.engine.services.wire_log import WireLog
from vibey.infrastructure.engine.services.worker_launcher import WorkerLauncher
from vibey.infrastructure.engine.services.worker_processes import WorkerProcesses
from vibey.infrastructure.engine.services.worker_stopper import WorkerStopper


class Main(MainInterface):
    """The module-level members that lived in `vibey.cli.engine.controllers.main`."""

    SigtermLatch.sigterm_latch().arm()

    app = typer.Typer(name="vibey", no_args_is_help=True)

    RawErrors = Annotated[
        bool,
        typer.Option(
            "--traceback",
            help="Let a vibey error raise with its Python traceback instead of one sentence and "
            "exit 3 (for debugging vibey itself).",
        ),
    ]

    IgnoreSabbath = Annotated[
        bool,
        typer.Option(
            "--ignore-sabbath",
            rich_help_panel="Advanced",
            help=(
                "Run even while the Sabbath window (sub-doctrine 8.i) would rest this command. "
                "For this one command only: it is said on stderr when it applies, and nothing is "
                "stored. The environment alternative is VIBEY_SABBATH_ENABLED=0"
            ),
        ),
    ]

    design_app = typer.Typer(name="design", invoke_without_command=True)

    app.add_typer(design_app, name="design")

    plan_app = typer.Typer(
        name="plan", no_args_is_help=True, help="Read and correct what BUILD will run."
    )

    app.add_typer(plan_app, name="plan")

    @staticmethod
    @plan_app.command("show")
    def show_plan(project_id: UUID) -> None:
        """List the planned work items with their verification commands."""
        with Errors.guard():
            asyncio.run(PlanCommand().show(project_id))

    @staticmethod
    @plan_app.command("set-command")
    def set_plan_command(
        project_id: UUID,
        item: Annotated[str, typer.Argument(help="The work item, as `plan show` names it.")],
        number: Annotated[int, typer.Argument(help="Which command, counted from 1.")],
        command: Annotated[str, typer.Argument(help="The new command, quoted.")],
    ) -> None:
        """Replace one verification command of an item that has not run yet."""
        with Errors.guard():
            asyncio.run(PlanCommand().set_command(project_id, item, number, command))

    @staticmethod
    @plan_app.command("remove-dependency")
    def remove_plan_dependency(
        project_id: UUID,
        item: Annotated[str, typer.Argument(help="The item that waits, as `plan show` names it.")],
        dependency: Annotated[str, typer.Argument(help="The item it should stop waiting for.")],
    ) -> None:
        """Let an item that has not run stop waiting for another."""
        with Errors.guard():
            asyncio.run(PlanCommand().remove_dependency(project_id, item, dependency))

    app.add_typer(Llm.llm_app, name="llm")

    visual_app = typer.Typer(name="visual", invoke_without_command=True)

    app.add_typer(visual_app, name="visual")

    deploy_app = typer.Typer(name="deploy", invoke_without_command=True)

    app.add_typer(deploy_app, name="deploy")

    ledger_app = typer.Typer(name="ledger", invoke_without_command=True)

    app.add_typer(ledger_app, name="ledger")

    ledger_app.command("search")(LedgerSearchSupport.ledger_search)

    ledger_app.command("forge-capture")(LedgerForgeCaptureSupport.ledger_forge_capture)

    ledger_app.command("export")(LedgerPublicationSupport.ledger_export)

    ledger_app.command("site")(LedgerPublicationSupport.ledger_site)

    ledger_app.command("tiers")(LedgerStorageSupport.ledger_tiers)

    ledger_app.command("archive")(LedgerStorageSupport.ledger_archive)

    ledger_app.command("verify")(LedgerStorageSupport.ledger_verify)

    ledger_app.command("restore")(LedgerStorageSupport.ledger_restore)

    measure_app = typer.Typer(name="measure", invoke_without_command=True)

    app.add_typer(measure_app, name="measure")

    measure_app.command("show")(MeasureSupport.measure_show)

    measure_app.command("ingest")(MeasureSupport.measure_ingest)

    app.add_typer(QueueSupport.queue_app, name="queue")

    app.add_typer(SurfaceSupport.surface_app, name="surface")

    app.add_typer(LoopSupport.loop_app, name="loop")

    app.command("loop-service")(LoopSupport.loop_service)

    app.add_typer(BudgetSupport.budget_app, name="budget")

    app.command("abandon")(Abandon.abandon)

    app.add_typer(ConfigSupport.config_app, name="config")

    # One `test` app: each operator command registers on it when its module is imported.
    (test_app,) = {
        HarnessStatusCommand.test_app,
        HarnessDeadLettersCommand.test_app,
        HarnessRequeueCommand.test_app,
    }
    app.add_typer(test_app, name="test")

    # The one `test-harness` app: `execute` and `serve` are registered on it by their modules.
    app.add_typer(HarnessServeCommand.harness_app, name="test-harness", hidden=True)

    app.add_typer(UltraCommand.ultra_app, name="ultra")

    app.add_typer(Driver.driver_app, name="driver")

    app.add_typer(SupervisorCommand.supervisor_app, name="supervisor")

    app.add_typer(SearxngCommand.searxng_app, name="searxng")

    app.add_typer(StateCommand.state_app, name="state")

    app.add_typer(CorpusCommand.corpus_app, name="corpus")

    @staticmethod
    def _version_callback(value: bool) -> None:
        # A Typer eager-option callback: a bare function by construction (Typer binds it by name).
        if value:
            for line in VersionReport.version_report().lines():
                typer.echo(line)
            raise typer.Exit()

    @staticmethod
    @app.callback()
    def main(
        ctx: typer.Context,
        version: bool = typer.Option(
            False,
            "--version",
            "-v",
            callback=_version_callback,
            is_eager=True,
            help="Print the vibey-engine version and exit (-v is this flag, "
            "even before a subcommand; the verbose flag is -d).",
        ),
        verbose: int = typer.Option(
            0,
            "--verbose",
            "-d",
            count=True,
            help="More detail: -d debug, -dd also third-party libraries, -ddd full payloads "
            "(every request to the local model and its reply, streamed, in a wire log: "
            "follow it with `vibey llm tail`).",
        ),
        quiet: bool = typer.Option(False, "--quiet", "-q", help="Warnings and errors only."),
        log_level: str | None = typer.Option(
            None, "--log-level", help="DEBUG, INFO, WARNING, ERROR or CRITICAL. Overrides -d."
        ),
        log_file: Annotated[
            Path | None,
            typer.Option("--log-file", help="Also write redacted JSON lines to this file."),
        ] = None,
        workflows: bool = typer.Option(
            False,
            "--workflows",
            "-w",
            help="Run the command on this repository's GitHub-hosted runners "
            "(.github/workflows/vibey-remote.yml) instead of here, and print what it printed "
            "there. Needs `gh`; VIBEY_WORKFLOWS_* choose the repository, branch and wait.",
        ),
    ) -> None:
        """vibey: your AI principal software engineer, from specification to reviewed code."""
        del version
        CliComposition.bind(ctx)
        if workflows:
            # `run` reads the flag before parsing; reaching here means it was bypassed.
            typer.echo("Error: -w/--workflows is read by the `vibey` command itself", err=True)
            raise typer.Exit(code=2)
        try:
            resolve = CliComposition.current().log_plan or EngineVerbosity.resolve_log_plan
            # `doctor` prints its own report; its log lines, each written twice (for a
            # person and as JSON), buried it. `-d` and `--log-level` bring them back.
            if ctx.invoked_subcommand == "doctor" and not verbose and log_level is None:
                quiet = True
            plan = resolve(verbose=verbose, quiet=quiet, log_level=log_level)
        except ValueError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=2) from exc
        EngineLogging.configure_logging(plan, log_file=log_file)
        if plan.include_payloads and WireLog.WIRE_LOG_ENV not in os.environ:
            os.environ[WireLog.WIRE_LOG_ENV] = str(WireLog.default_wire_log_path())
            typer.echo(
                f"vibey: LLM wire log {os.environ[WireLog.WIRE_LOG_ENV]} (follow it: vibey llm tail)",
                err=True,
            )

    app.command("search")(Web.search_command)

    app.command("fetch")(Web.fetch_command)

    @staticmethod
    def _claude_processes() -> ClaudeLoopProcessFactoryInterface:
        return CliComposition.current().claude_processes or ClaudeLoopProcessFactory()

    @staticmethod
    def _claude_session(
        resources: AppResources,
        project: ProjectRecord,
        *,
        owner: str,
        max_turns: int,
        max_dollars: float,
        spend_recorder: ClaudeloopProcess.SpendRecorder,
    ) -> tuple[BoundedClaudeLoopInterface, IsolationLevel]:
        """DESIGN's and DECOMPOSE's claudeloop session: a local process, or, under
        `[engines] invocation = "service"`, the same command sent through its loop."""
        service = BootstrapSupport.service_mode(resources, owner=owner)
        if service is None:
            return Main._claude_processes().build(
                project.config,
                max_turns=max_turns,
                max_dollars=max_dollars,
                spend_recorder=spend_recorder,
            )
        return service.claude_process(
            project.config,
            cwd=project.repo_path,
            max_turns=max_turns,
            max_dollars=max_dollars,
            spend_recorder=spend_recorder,
        )

    @staticmethod
    def _sabbath() -> SabbathCommandInterface:
        return CliComposition.current().sabbath or Sabbath.sabbath()

    @staticmethod
    def _composed_engine(adapter: EngineAdapterInterface) -> EngineAdapterInterface:
        """`adapter`, or what the composition puts in its place (#426)."""
        replace_with = CliComposition.current().engine_adapter
        return adapter if replace_with is None else replace_with(adapter)

    @staticmethod
    async def _enqueue_design(project_id: UUID, *, priority: bool = False) -> str:
        # The transition-and-enqueue logic lives in the application layer so the
        # Kubernetes operator starts projects through the same path this does.
        async with CliComposition.current().open_app() as resources:
            job_id = await ProjectKickoff.enqueue_design_interview(
                projects=resources.projects,
                jobs=resources.jobs,
                project_id=project_id,
                priority=resources.queue_priority if priority else None,
            )
            return str(job_id)

    @staticmethod
    def _sovereign_turns(
        *,
        ledger: PostgresLedgerRepositoryInterface,
        projects: ProjectStoreInterface,
        project_id: UUID,
    ) -> ModelTurnRecorderInterface:
        """What every local-model client built here ledgers its turns through (7.c).

        Shared by `work` and `worker`, so neither can build a client that leaves its
        turns unrecorded. The engine is named by the sovereign provider itself.
        """
        return LedgerModelTurnRecorder(
            ledger=ledger,
            projects=projects,
            project_id=project_id,
            engine_id=GptossloopDesignProvider.engine_id,
        )

    @staticmethod
    def _build_spend_recorder(
        ledger: PostgresLedgerRepositoryInterface,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        *,
        engine_id: EngineId,
    ) -> ClaudeloopProcess.SpendRecorder:
        """Record a live run's spend where the budget brake can see it.

        LedgerBudgetSource sums TurnCompleted and BudgetSpent. The BUILD path
        gets TurnCompleted for free because LoopProcessAdapter tails the
        engine's events.jsonl into the ledger. The DESIGN path runs claudeloop
        directly and read that same file only for the last assistant message,
        so its spend reached nothing -- the brake computed $0 for DESIGN and
        could never trip, whatever cap the project carried. BudgetSpent with
        explicit dollars/turns is the vendor-neutral shape the brake already
        counts, so this needs no new event kind and no new counting logic.
        """
        from vibey.domain.engine.models.provenance import Provenance
        from vibey.domain.engine.services.ledger import Ledger
        from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft

        async def record(turns: int, dollars: float) -> None:
            payload: dict[str, object] = {"turns": turns, "dollars": dollars}
            await ledger.append(
                LedgerEventDraft(
                    project_id=project_id,
                    cycle=cycle,
                    phase=phase,
                    kind=EventKind.BUDGET_SPENT,
                    engine_id=engine_id,
                    job_id=None,
                    causation_id=None,
                    correlation_id=DeliveryCorrelation().for_project(project_id).value,
                    provenance=Provenance.TRUSTED,
                    produced_at=datetime.now(UTC),
                    payload=payload,
                    digest=Ledger.digest_event(payload),
                )
            )

        return record

    @staticmethod
    def _intake_source(url: str | None, kind: str | None, offer: str | None) -> IntakeSource | None:
        """The `--source-url` options as a validated source, or None when none was given."""
        if url is None:
            if kind is not None or offer is not None:
                raise typer.BadParameter(
                    "describes a --source-url; give the URL too",
                    param_hint="--source-kind/--offer",
                )
            return None
        if kind is not None and kind not in set(IntakeSourceKind):
            raise typer.BadParameter(
                f"must be one of {', '.join(IntakeSourceKind)}", param_hint="--source-kind"
            )
        chosen = IntakeSourceKind.OTHER if kind is None else IntakeSourceKind(kind)
        try:
            return IntakeSource(url, chosen, offer or "")
        except ValueError as exc:
            hint = "--offer" if str(exc).startswith("offer") else "--source-url"
            raise typer.BadParameter(str(exc), param_hint=hint) from exc

    @staticmethod
    async def _record_source(
        ledger: PostgresLedgerRepositoryInterface, project: ProjectRecord, source: IntakeSource
    ) -> None:
        from vibey.domain.engine.models.provenance import Provenance
        from vibey.domain.engine.services.ledger import Ledger
        from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft

        payload: dict[str, object] = dict(source.to_payload())
        await ledger.append(
            LedgerEventDraft(
                project_id=project.project_id,
                cycle=project.cycle,
                # A project is recorded as it is created, so it is in INTAKE.
                phase=Phase.INTAKE,
                kind=EventKind.PROJECT_SOURCE_RECORDED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=DeliveryCorrelation().for_project(project.project_id).value,
                provenance=Provenance.UNTRUSTED,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )

    DIRECT_BUILD_ACTOR = "new-direct-build"

    CHECK_SOURCES = {
        "flag": "from --check",
        "gates": "from [gates]",
        "detected": "found in the repository",
        "written": "the work must write it",
        "plan": "from your plan",
    }

    @staticmethod
    def _usage(message: str) -> NoReturn:
        typer.echo(message, err=True)
        raise typer.Exit(Errors.EXIT_USAGE)

    @staticmethod
    def _refuse_contradictions(
        *,
        intake: str | None,
        intake_file: Path | None,
        build: bool,
        plan: Path | None,
        checks: tuple[str, ...],
        accept_spec_json: Path | None,
    ) -> None:
        if intake is not None and intake_file is not None:
            Main._usage("--intake and --intake-file both give the task: give one")
        if plan is not None:
            if checks:
                Main._usage("--plan's items carry their own commands: drop --check")
            if accept_spec_json is not None or intake or intake_file is not None:
                Main._usage("--plan is the whole request: drop --accept-spec-json and the intake")
            return
        if checks and not build:
            Main._usage("--check belongs to --build: add that flag, or drop it")
        if build and accept_spec_json is None and not intake and intake_file is None:
            Main._usage("--build needs a task: give --intake, --intake-file or --accept-spec-json")

    @staticmethod
    def _direct_start(
        *,
        plan: Path | None,
        supplied: DesignSpec | None,
        intake: str | None,
        checks: tuple[str, ...],
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        reader = DirectStartReader()
        try:
            if plan is not None:
                return reader.plan(plan, config=config)
            if supplied is not None:
                return reader.supplied(checks=checks, repo=repo, config=config)
            return reader.task(intake or "", checks=checks, repo=repo, config=config)
        except (OSError, ValueError, KeyError) as exc:
            Main._usage(f"{'--plan ' + str(plan) if plan is not None else '--build'}: {exc}")

    @staticmethod
    @app.command("new")
    def new_project(
        name: Annotated[
            str,
            typer.Argument(
                metavar="NAME",
                help="A name for the project, shown by `vibey projects`. It is a label: vibey "
                "does not require it to be unique, and the project is identified by its id and "
                "its checkout (--repo).",
            ),
        ],
        repo: Annotated[Path, typer.Option("--repo")] = Path("."),
        intake: Annotated[
            str | None,
            typer.Option(
                "--intake",
                help="Initial issue/task text to seed the DESIGN ledger with",
            ),
        ] = None,
        max_cycles: Annotated[
            int, typer.Option("--max-cycles", rich_help_panel="Spending and turn limits", min=1)
        ] = 10,
        max_cycle_dollars: Annotated[
            float | None,
            typer.Option(
                "--max-cycle-dollars",
                rich_help_panel="Spending and turn limits",
                min=0.01,
                help="Cap engine spend per cycle; exceeding it parks a "
                "budget_exhausted gate instead of starting more sessions",
            ),
        ] = None,
        max_cycle_turns: Annotated[
            int | None,
            typer.Option(
                "--max-cycle-turns",
                rich_help_panel="Spending and turn limits",
                min=1,
                help="Cap engine turns per cycle",
            ),
        ] = None,
        skills_context_mode: Annotated[
            str,
            typer.Option(
                "--skills-context-mode",
                rich_help_panel="Skills",
                help="Skills retrieval mode: off, shadow (measure only), or inject",
            ),
        ] = "off",
        skills_context_budget: Annotated[
            int,
            typer.Option(
                "--skills-context-budget", rich_help_panel="Skills", min=1_000, max=32_000
            ),
        ] = 6_000,
        design_default_scope: Annotated[
            str | None,
            typer.Option(
                "--design-default-scope",
                rich_help_panel="Advanced",
                help="Whose appetite a DESIGN question's default follows: narrowest (a question "
                "proposing an artefact the intake does not name defaults to No) or model. "
                "Overrides [design.interview] default_scope; unset keeps it (default narrowest)",
            ),
        ] = None,
        no_deploy: Annotated[
            bool,
            typer.Option(
                "--no-deploy",
                help="Finish locally after REVIEW without asking about deployment, whichever "
                "worker runs it. Stored as deploy.skip = true",
            ),
        ] = False,
        review: Annotated[
            bool,
            typer.Option(
                "--review",
                help="For code that already exists: skip design and build and start at review. "
                "Accept to finish, or ask for changes to design and build them",
            ),
        ] = False,
        deploy: Annotated[
            bool,
            typer.Option(
                "--deploy",
                help="For code that already exists: skip design, build and review and start "
                "at the deployment interview",
            ),
        ] = False,
        accept_spec_json: Annotated[
            Path | None,
            typer.Option(
                "--accept-spec-json",
                rich_help_panel="Advanced",
                help=(
                    "Skip DESIGN: this reviewed spec JSON (the file `vibey design accept --spec-json` "
                    "takes) is the design. The project is created, the spec accepted with visual "
                    "design declined, and BUILD's decomposition enqueued: no interview, no research "
                    "and no spec synthesis, so nothing waits for you or for a model."
                ),
            ),
        ] = None,
        build: Annotated[
            bool,
            typer.Option(
                "--build",
                rich_help_panel="Skip planning",
                help=(
                    "Start straight in BUILD: the task from --intake or --intake-file is the "
                    "design, built as one item. No interview, research or planning call."
                ),
            ),
        ] = False,
        plan: Annotated[
            Path | None,
            typer.Option(
                "--plan",
                rich_help_panel="Skip planning",
                help=(
                    'Start straight in BUILD from your own work plan: JSON with "items" (and '
                    'optionally "objective" and "criteria"), each item with a verification command.'
                ),
            ),
        ] = None,
        check: Annotated[
            list[str] | None,
            typer.Option(
                "--check",
                rich_help_panel="Skip planning",
                help=(
                    "With --build: a command that proves the work; repeatable. Without it, the "
                    "[gates] test command, one found in the repository, or a script the work writes."
                ),
            ),
        ] = None,
        intake_file: Annotated[
            Path | None,
            typer.Option(
                "--intake-file",
                rich_help_panel="Skip planning",
                help="Read the task text from a file, such as a Markdown spec, instead of --intake.",
            ),
        ] = None,
        source_url: Annotated[
            str | None,
            typer.Option(
                "--source-url",
                rich_help_panel="Where the work came from",
                help="The http(s) URL where this work was found, recorded on the ledger",
            ),
        ] = None,
        source_kind: Annotated[
            str | None,
            typer.Option(
                "--source-kind",
                rich_help_panel="Where the work came from",
                help="forge-issue, help-wanted, bounty, proposal or other (the default)",
            ),
        ] = None,
        offer: Annotated[
            str | None,
            typer.Option(
                "--offer",
                rich_help_panel="Where the work came from",
                help="What the source says it pays, recorded verbatim; never a payment",
            ),
        ] = None,
        ignore_sabbath: Main.IgnoreSabbath = False,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print JSON instead: project_id, name and outcome, one document on stdout.",
            ),
        ] = False,
    ) -> None:
        """Create a project and enqueue its first DESIGN interview (or, with a spec, skip DESIGN)."""
        Sabbath.sabbath().decline_if_resting("new", ignore=ignore_sabbath)
        checks = tuple(check or ())
        direct_requested = build or review or plan is not None
        if review:
            if build or plan is not None:
                Main._usage("--review skips the build: drop --build and --plan")
            if accept_spec_json is None and not intake and intake_file is None:
                Main._usage(
                    "--review needs to know what the code is for: give --intake, "
                    "--intake-file or --accept-spec-json"
                )
        if deploy:
            ignored = {
                "--intake": intake,
                "--intake-file": intake_file,
                "--build": build,
                "--review": review,
                "--plan": plan,
                "--check": checks,
                "--accept-spec-json": accept_spec_json,
                "--no-deploy": no_deploy,
            }
            if given := [flag for flag, value in ignored.items() if value]:
                Main._usage(
                    f"--deploy starts at deployment, so it takes no {', '.join(given)}: there "
                    "is nothing to design or build, and the deployment interview asks its own "
                    "questions"
                )
        Main._refuse_contradictions(
            intake=intake,
            intake_file=intake_file,
            build=build or review,
            plan=plan,
            checks=checks,
            accept_spec_json=accept_spec_json,
        )
        if intake_file is not None:
            try:
                intake = intake_file.read_text(encoding="utf-8")
            except (OSError, ValueError) as exc:
                Main._usage(f"--intake-file {intake_file}: {exc}")
        supplied: DesignSpec | None = None
        if accept_spec_json is not None:
            try:
                supplied = Main._load_spec(accept_spec_json)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                # Before a project exists: a spec that cannot be read must not leave one behind.
                typer.echo(f"--accept-spec-json {accept_spec_json}: {exc!r}", err=True)
                raise typer.Exit(Errors.EXIT_USAGE) from exc
        # Before a project exists: a source that cannot be recorded must not leave one behind.
        source = Main._intake_source(source_url, source_kind, offer)

        start: DirectStart | None = None

        async def create() -> tuple[str, str]:
            nonlocal start
            if skills_context_mode not in {"off", "shadow", "inject"}:
                raise typer.BadParameter(
                    "must be off, shadow, or inject", param_hint="--skills-context-mode"
                )
            allowed_scopes = {scope.value for scope in DefaultScope}
            if design_default_scope is not None and design_default_scope not in allowed_scopes:
                raise typer.BadParameter(
                    f"must be one of {', '.join(sorted(allowed_scopes))}",
                    param_hint="--design-default-scope",
                )
            config: dict[str, object] = {"project": {"name": name, "repo": str(repo)}}
            try:
                config.update(
                    ConfigLoader.load_runtime_config_from_path(repo.resolve() / "vibey.toml")
                )
            except ValueError as exc:
                # A forbidden [gates] or [engine_environment] entry is refused here, before
                # a project exists that the worker would then refuse to build.
                typer.echo(f"vibey.toml: {exc}")
                raise typer.Exit(Errors.EXIT_USAGE) from exc
            if max_cycle_dollars is not None:
                config["max_cycle_dollars"] = max_cycle_dollars
            if max_cycle_turns is not None:
                config["max_cycle_turns"] = max_cycle_turns
            if skills_context_mode != "off":
                config["skills_context"] = {
                    "mode": skills_context_mode,
                    "budget": skills_context_budget,
                }
            if design_default_scope is not None:
                # The flag beats the file, and only the one key: the rest of a declared
                # [design] table stays as vibey.toml wrote it.
                design = dict(cast(Mapping[str, object], config.get("design", {})))
                interview = dict(cast(Mapping[str, object], design.get("interview", {})))
                interview["default_scope"] = design_default_scope
                design["interview"] = interview
                config["design"] = design
            if no_deploy:
                # Added to a declared [deploy] table, so its target and iac stay as written.
                table = dict(cast(Mapping[str, object], config.get("deploy", {})))
                config["deploy"] = {**table, "skip": True}
            if direct_requested:
                # Before a project exists: a request BUILD could not run leaves none behind.
                start = Main._direct_start(
                    plan=plan,
                    supplied=supplied,
                    intake=intake,
                    checks=checks,
                    repo=repo,
                    config=config,
                )
            async with CliComposition.current().open_app() as resources:
                project = await resources.projects.create(
                    name,
                    repo,
                    max_cycles=max_cycles,
                    config=config,
                )
                if source is not None:
                    await Main._record_source(resources.ledger, project, source)
                if intake:
                    await resources.design_ledger.append(
                        project.project_id,
                        project.cycle,
                        None,
                        None,
                        DesignEvent(
                            kind=EventKind.TRANSCRIPT_RECORDED,
                            provenance=Provenance.UNTRUSTED,
                            produced_at=datetime.now(UTC),
                            payload={"text": intake, "source": "github-issue"},
                        ),
                    )
                if deploy:
                    opted = await resources.deployment_starts.start(
                        project.project_id, by=ProcessCaller().current().name
                    )
                    return (
                        str(project.project_id),
                        f"design, build and review skipped; entered {opted.phase.value}",
                    )
                if review:
                    existing = cast(DirectStart, start)
                    reviewed = await ProjectKickoff.start_in_review(
                        projects=resources.projects,
                        specs=resources.design_specs,
                        jobs=resources.jobs,
                        project_id=project.project_id,
                        spec=cast(DesignSpec, supplied or existing.spec),
                        run_commands=existing.checks,
                    )
                    return (
                        str(project.project_id),
                        f"design and build skipped; entered {reviewed.phase.value}",
                    )
                if start is not None or supplied is not None:
                    # Only a supplied spec has none of its own, and then `supplied` is it.
                    spec = cast(
                        DesignSpec,
                        supplied if start is None or start.spec is None else start.spec,
                    )
                    accepted = await ProjectKickoff.accept_supplied_design(
                        projects=resources.projects,
                        specs=resources.design_specs,
                        acceptor=DesignAcceptanceService(
                            projects=resources.projects,
                            ledger=resources.design_ledger,
                            specs=resources.design_specs,
                            jobs=resources.jobs,
                            clock=SystemClock(),
                        ),
                        project_id=project.project_id,
                        spec=spec,
                        accepted_by=(
                            ProjectKickoff.SUPPLIED_SPEC_ACTOR
                            if start is None
                            else Main.DIRECT_BUILD_ACTOR
                        ),
                        direct=None if start is None else start.direct,
                    )
                    return str(
                        project.project_id
                    ), f"design skipped; entered {accepted.phase.value}"
            return str(
                project.project_id
            ), f"design job {await Main._enqueue_design(project.project_id)}"

        with Errors.guard():
            project_id, outcome = asyncio.run(create())
        if as_json:
            document: dict[str, object] = {
                "project_id": project_id,
                "name": name,
                "outcome": outcome,
            }
            if start is not None:
                document["check"] = list(start.checks)
            typer.echo(json.dumps(document, sort_keys=True))
            return
        typer.echo(f"project {project_id}\n{outcome}")
        if deploy:
            typer.echo(Main._deploy_next(project_id))
        if start is not None:
            typer.echo(f"check: {'; '.join(start.checks)} ({Main.CHECK_SOURCES[start.source]})")
            typer.echo(f"next: vibey worker --project {project_id}")

    app.command("serve")(Serve.serve)

    app.command("mcp")(Mcp.mcp)

    app.command("acp")(AcpCommand.acp)

    app.command("connect")(ConnectCommand.connect)

    app.add_typer(HubPair.hub_app, name="hub")

    EXPLAIN = ErrorExplainer()

    @staticmethod
    @app.command("explain")
    def explain(
        code: Annotated[
            str | None,
            typer.Argument(help="An error code such as E0007, as printed under an `Error:` line."),
        ] = None,
        list_all: Annotated[
            bool, typer.Option("--list", help="Print every code and its title instead.")
        ] = False,
    ) -> None:
        """Explain an error code: what caused it and what to do about it. Needs no database."""
        if list_all:
            typer.echo(Main.EXPLAIN.listing())
            return
        if code is None:
            typer.echo(
                "Error: give a code, such as `vibey explain E0001`, or use --list.", err=True
            )
            raise typer.Exit(code=Errors.EXIT_USAGE)
        status, text = Main.EXPLAIN.explain(code)
        typer.echo(text, err=status != 0)
        if status:
            raise typer.Exit(code=status)

    @staticmethod
    @app.command("sabbath")
    def sabbath_status() -> None:
        """The Sabbath window on this host (sub-doctrine 8.i): zone, location source, and when
        the current or next rest ends. Reads only; never held."""
        for line in Sabbath.sabbath().status():
            typer.echo(line)

    @staticmethod
    @app.command("eternity")
    def eternity_status() -> None:
        """ETERNITY on this host: one lane at a time, a duty cycle, and what the host reads
        now (#1178). Reads only; never held."""
        try:
            lines = EternityCommand().status()
        except ValueError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(Errors.EXIT_USAGE) from exc
        for line in lines:
            typer.echo(line)

    @staticmethod
    @app.command("projects")
    def list_projects(
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print a JSON array instead: one object per project, newest first.",
            ),
        ] = False,
    ) -> None:
        """List every project, newest first: its id, phase, cycle, and open gates."""
        with Errors.guard():
            asyncio.run(Projects.projects().run(as_json=as_json))

    @staticmethod
    @app.command("gates")
    def list_gates(
        project_id: Annotated[
            UUID | None,
            typer.Argument(help="Only this project's gates; defaults to every project's."),
        ] = None,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help='Print JSON instead: {"gates": [...]}, oldest first.',
            ),
        ] = False,
        remind: Annotated[
            bool,
            typer.Option(
                "--remind",
                rich_help_panel="Reminders",
                help="Send the notices now due instead: a raise notice for any gate with none "
                "on record, else each gate's next reminder on its project's schedule. Every "
                "notice is recorded as delivered or undeliverable. What an idle worker runs; "
                "schedule it where no worker idles.",
            ),
        ] = False,
        dry_run: Annotated[
            bool,
            typer.Option(
                "--dry-run",
                rich_help_panel="Reminders",
                help="With --remind: list the notices that are due, and send and record nothing.",
            ),
        ] = False,
    ) -> None:
        """List open gates, oldest first, each with the `vibey answer` command that answers it."""
        if dry_run and not remind:
            typer.echo("--dry-run applies only with --remind", err=True)
            raise typer.Exit(Errors.EXIT_USAGE)
        with Errors.guard():
            if remind:
                asyncio.run(
                    GateNoticesSupport.gate_reminders().run(
                        project_id, as_json=as_json, dry_run=dry_run
                    )
                )
            else:
                asyncio.run(Gates.gates().run(project_id, as_json=as_json))

    @staticmethod
    @design_app.callback(invoke_without_command=True)
    def design(ctx: typer.Context) -> None:
        """Enqueue or resume the project's DESIGN interview, or manage it via subcommands."""
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    @design_app.command("resume")
    def resume_design(
        project_id: UUID,
        priority: Annotated[
            bool,
            typer.Option(
                "--priority",
                help="Enqueue the interview bumped: it runs next, after whatever is "
                "running (`vibey queue bump`, ADR-0054).",
            ),
        ] = False,
    ) -> None:
        """Enqueue or resume the project's DESIGN interview."""
        with Errors.guard():
            typer.echo(
                f"design job {asyncio.run(Main._enqueue_design(project_id, priority=priority))}"
            )

    @staticmethod
    def _local_engines_from_toml(root: Path | None = None) -> LocalEngineSettings:
        """The local-engine settings `vibey doctor` reads: `./vibey.toml` under the environment.

        The same resolver the worker asks (ADR-0038), fed the file instead of the stored
        project record, so the health check and the dispatcher agree about which engines
        exist. They disagreed before: the worker ran qwenloop while `doctor` could not list
        it. Module-level, like the typer commands that call it, because it is the CLI's
        own reading of the working directory -- nothing else reads config from there.
        """
        return LocalEngineSettings.from_toml(
            (root or Path.cwd()) / "vibey.toml", environ=os.environ
        )

    _passwordless_reach_section = DoctorProbes.local_database_doctor().passwordless

    """`vibey doctor`'s password-less-access line (SECURITY.md §5), now in `cli/doctor_probes.py`;
kept under this name for the same reason as `_database_security_section`."""

    @staticmethod
    def _postgres_status_line(status: PostgresStatus) -> str:
        """Render the local database check in the same compact style as engine doctor."""
        return DoctorFormat.postgres_line(status)

    @staticmethod
    def _parse_question_answers(items: tuple[str, ...]) -> dict[str, object]:
        answers: dict[str, str] = {}
        for item in items:
            question_id, separator, answer = item.partition("=")
            if not separator or not question_id.strip():
                raise InvalidAnswer("each answer must use QUESTION_ID=ANSWER")
            answers[question_id.strip()] = answer
        return {"answers": answers}

    @staticmethod
    @app.command("answer")
    def answer(
        gate_id: Annotated[
            UUID,
            typer.Argument(
                metavar="GATE_ID",
                help="The gate to answer: the id `vibey gates` prints beside each open gate.",
            ),
        ],
        answers: Annotated[
            list[str] | None,
            typer.Argument(
                metavar="[QUESTION_ID=ANSWER]...",
                help="Answers to an interview gate's questions, one QUESTION_ID=ANSWER each.",
            ),
        ] = None,
        choice: Annotated[
            str | None,
            typer.Option("--choice", help='Answer a choice gate: sends {"choice": VALUE}'),
        ] = None,
        verdict: Annotated[
            str | None,
            typer.Option("--verdict", help='Answer a verdict gate: sends {"verdict": VALUE}'),
        ] = None,
        notes: Annotated[
            str | None,
            typer.Option("--notes", help="With --choice: what to change, sent with the choice."),
        ] = None,
        raw: Annotated[
            str | None,
            typer.Option(
                "--raw", rich_help_panel="Advanced", help="Answer with an arbitrary JSON object"
            ),
        ] = None,
        defaults: Annotated[
            bool,
            typer.Option(
                "--defaults",
                help="Interview gates: accept every question's default "
                "(combinable with positional pairs, which win)",
            ),
        ] = False,
        by: Annotated[
            str | None,
            typer.Option(
                "--by",
                rich_help_panel="Advanced",
                help="The name this answer is recorded under, for a tool that runs the command "
                "(it names itself). Defaults to the account running it. "
                "A label for the record, not a permission: the account is recorded beside it.",
            ),
        ] = None,
        request_id: Annotated[
            str | None,
            typer.Option(
                "--request-id",
                rich_help_panel="Advanced",
                help="Name this request so a retry is safe: the same id with the same answer "
                "is a no-op once it has landed. Without one, every run is a new request, and "
                "a gate already answered refuses it.",
            ),
        ] = None,
    ) -> None:
        """Answer a parked gate: QUESTION_ID=ANSWER pairs, --choice, --verdict, or --raw.

        Interview gates take the positional pairs or --defaults (question keys
        are model-minted and vary per run; --defaults needs none); review gates
        take --verdict (accept/changes/cancel/approve/request_changes);
        deployment and triage gates take --choice; --raw covers any other shape.

        A gate is answered once. A second answer is refused (exit 3) and the
        first stands; `--request-id` makes a retry of the same answer a no-op.
        """
        modes = [m for m in (answers, choice, verdict, raw) if m]
        if notes and choice is None:
            typer.echo("--notes goes with --choice")
            raise typer.Exit(2)
        if defaults and (choice or verdict or raw):
            typer.echo("--defaults only combines with positional QUESTION_ID=ANSWER pairs")
            raise typer.Exit(2)
        if len(modes) != 1 and not defaults:
            typer.echo(
                "provide exactly one of: QUESTION_ID=ANSWER pairs, --choice, --verdict, --raw"
            )
            raise typer.Exit(2)

        payload: dict[str, object]
        if choice is not None:
            payload = {"choice": choice}
            if notes:
                payload["notes"] = notes
        elif verdict is not None:
            payload = {"verdict": verdict}
        elif raw is not None:
            try:
                decoded = json.loads(raw)
            except json.JSONDecodeError as exc:
                typer.echo(f"--raw must be valid JSON: {exc}")
                raise typer.Exit(2) from exc
            if not isinstance(decoded, dict):
                typer.echo("--raw must be a JSON object")
                raise typer.Exit(2)
            payload = decoded
        else:
            payload = Main._parse_question_answers(tuple(answers or ()))
            if defaults:
                payload["accept_defaults"] = True

        async def submit() -> GateAnswerOutcome:
            async with CliComposition.current().open_app() as resources:
                return await resources.gate_answers.answer(
                    gate_id, payload, by=by, request_id=request_id
                )

        with Errors.guard():
            outcome = asyncio.run(submit())
        if outcome.replayed:
            typer.echo(f"already answered {gate_id} by this request; nothing changed")
        else:
            typer.echo(f"answered {gate_id} as {outcome.record.answered_by}")

    _SOVEREIGN_PROBE_TIMEOUT_SECONDS = 1800.0

    _OLLAMA_MODEL_HELP = (
        "Local model for --provider gptossloop, and for VISUAL_DESIGN under every provider "
        "but scripted. Default: "
        f"${OllamaChat.OLLAMA_MODEL_ENV}, else {OllamaChat.DEFAULT_OLLAMA_MODEL}. The server is ${OllamaChat.OLLAMA_URL_ENV}."
    )

    _PROVIDERS = ("scripted", "claudeloop", "gptossloop")

    _PROVIDER_ALIASES = {"qwenloop": "gptossloop"}

    _UNKNOWN_PROVIDER = (
        "provider must be "
        + ", ".join(f"'{name}'" for name in _PROVIDERS[:-1])
        + f", or '{_PROVIDERS[-1]}'"
    )

    _PROVIDER_HELP = (
        "DESIGN/DECOMPOSE provider: scripted, claudeloop, or gptossloop (the sovereign one, on "
        "Ollama). Default: claudeloop, the Claude Code CLI. "
        "An explicit value always wins; 'qwenloop' is read as gptossloop (ADR-0064)."
    )

    @staticmethod
    def _names_a_target(stored: object) -> bool:
        """Whether a stored `[deploy]` table says anything about where a project deploys."""
        return stored is not None and not (isinstance(stored, Mapping) and set(stored) == {"skip"})

    @staticmethod
    def _declared_deploy(project: ProjectRecord) -> DeployConfig:
        """The project's stored `[deploy]`; the repository's vibey.toml answers for a project
        that stored none, as those created before 3.0.0 did. A stored table holding only
        `skip` names no target, so the file still answers for one."""
        stored = project.config.get("deploy")
        if not Main._names_a_target(stored):
            path = project.repo_path / "vibey.toml"
            declared = ConfigLoader.load_runtime_config_from_path(path).get("deploy", {})
            stored = {
                **cast(Mapping[str, object], declared),
                **cast(Mapping[str, object], stored or {}),
            }
        return DeployConfig.from_mapping({"deploy": stored})

    @staticmethod
    def _ollama_transport(resources: AppResources) -> OllamaTransportInterface:
        """The local model's transport, measured (8.g) when there is a port to record to."""
        transport = UrllibOllamaTransport(opener=CliComposition.current().local_http)
        if resources.measurements is None:
            return transport
        return MeasuringOllamaTransport(
            transport,
            measurements=resources.measurements,
            clock=resources.clock,
            instance=platform.node(),
        )

    @staticmethod
    def _resolve_provider(explicit: str | None) -> str:
        """The provider to run: the operator's explicit choice, else `claudeloop`.

        The Claude Code CLI is the default engine (ADR-0107), so with no `--provider` DESIGN and
        DECOMPOSE run on claudeloop. `gptossloop`, the sovereign failover, is always a stated
        choice (`--provider gptossloop`). An old name is read as the provider it became, and said
        so on stderr. Module-level, like the typer commands that share it, so `work` and `worker`
        cannot disagree.
        """
        if explicit is None:
            return "claudeloop"
        renamed = Main._PROVIDER_ALIASES.get(explicit)
        if renamed is None:
            return explicit
        typer.echo(
            f"--provider {explicit} is now --provider {renamed} (ADR-0064): the sovereign "
            f"provider on {OllamaChat.DEFAULT_OLLAMA_MODEL}; running {renamed}",
            err=True,
        )
        return renamed

    @staticmethod
    def _visual_provider(
        provider: str,
        *,
        ollama_model: str | None,
        chat: OllamaChatClientInterface | None = None,
        turns: ModelTurnRecorderInterface | None = None,
        transport: OllamaTransportInterface | None = None,
    ) -> VisualInventoryProducerInterface:
        """VISUAL_DESIGN's inventory producer for a resolved provider name.

        Shared by `work` and `worker`, so the two cannot disagree. `scripted` is the offline
        fake. Every other provider runs the phase on the local model: no paid visual producer
        exists, and a declared paid provider relays through the sovereign host (8.b). `chat`
        is the client DESIGN already holds, so one server serves one model (8.c).
        """
        if provider == "scripted":
            return ScriptedVisualProvider()
        if provider not in Main._PROVIDERS:
            raise UnknownProvider(Main._UNKNOWN_PROVIDER)
        if chat is None:
            chat = OllamaChatClient.from_environment(
                os.environ, model=ollama_model, turns=turns, transport=transport
            )
        return GptossloopVisualProvider.from_environment(os.environ, chat=chat)

    @staticmethod
    async def _work_once(
        project_id: UUID,
        provider_opt: str | None,
        max_turns: int,
        max_dollars: float,
        ollama_model: str | None = None,
    ) -> bool:
        async with CliComposition.current().open_app() as resources:
            project = await resources.projects.get(project_id)
            if project is None:
                raise UnknownProject(f"unknown project {project_id}")
            if not isinstance(project.phase, Phase):
                raise WrongPhase(f"project phase {project.phase.value!r} is unknown; upgrade vibey")
            owner = f"cli-{os.getpid()}"
            if project.phase is Phase.VISUAL_DESIGN:
                # 8.b: VISUAL_DESIGN follows --provider as DESIGN does; `_visual_provider` is
                # the one rule `worker` applies too.
                worker = BootstrapSupport.build_visual_worker(
                    resources=resources,
                    provider=Main._visual_provider(
                        Main._resolve_provider(provider_opt),
                        ollama_model=ollama_model,
                        transport=Main._ollama_transport(resources),
                        turns=Main._sovereign_turns(
                            ledger=resources.ledger,
                            projects=resources.projects,
                            project_id=project.project_id,
                        ),
                    ),
                    owner=owner,
                    project=project,
                )
                return await worker.run_once(project_id)

            provider = Main._resolve_provider(provider_opt)
            design_provider: DesignProviderInterface
            if provider == "scripted":
                design_provider = ScriptedDesignProvider()
            elif provider == "claudeloop":
                # Given no web grant, the session is told so (`none:not-given`), as the worker's own
                # DESIGN session is: its `vibey search` then refuses rather than search as a person's.
                claude_process, session_isolation = Main._claude_session(
                    resources,
                    project,
                    owner=owner,
                    max_turns=max_turns,
                    max_dollars=max_dollars,
                    spend_recorder=Main._build_spend_recorder(
                        resources.ledger,
                        project.project_id,
                        project.cycle,
                        project.phase,
                        engine_id=EngineId.CLAUDELOOP,
                    ),
                )
                design_provider = ClaudeLoopDesignProvider(
                    process=claude_process,
                    worktree_path=project.repo_path,
                    isolation=session_isolation,
                )
            elif provider == "gptossloop":
                # Doctrine 8.a: the sovereign path is the preferred way to run, so it has to
                # be selectable here rather than reachable only through a paid engine.
                # VIBEY_OLLAMA_URL / VIBEY_OLLAMA_MODEL (or --ollama-model) choose the local
                # server and model. VIBEY_EVIDENCE_DIR is where the operator leaves reading
                # for the research stage; without it research parks a `research_evidence`
                # gate rather than inventing a source. `work` runs DESIGN only, so it has no
                # decomposer to choose -- `worker` does.
                design_provider = GptossloopDesignProvider.from_environment(
                    os.environ,
                    chat=OllamaChatClient.from_environment(
                        os.environ,
                        model=ollama_model,
                        transport=Main._ollama_transport(resources),
                        turns=Main._sovereign_turns(
                            ledger=resources.ledger,
                            projects=resources.projects,
                            project_id=project.project_id,
                        ),
                    ),
                )
            else:
                raise UnknownProvider(Main._UNKNOWN_PROVIDER)
            worker = BootstrapSupport.build_design_worker(
                resources=resources,
                project=project,
                provider=design_provider,
                owner=owner,
            )
            return await worker.run_once(project_id)

    @staticmethod
    @app.command("work")
    def work_once(
        project_id: UUID,
        provider: Annotated[
            str | None, typer.Option("--provider", help=Main._PROVIDER_HELP)
        ] = None,
        max_turns: Annotated[int, typer.Option("--max-turns", min=1)] = 1,
        max_dollars: Annotated[float, typer.Option("--max-dollars", min=0.01, max=10)] = 0.25,
        ollama_model: Annotated[
            str | None,
            typer.Option("--ollama-model", help=Main._OLLAMA_MODEL_HELP),
        ] = None,
        ignore_sabbath: Main.IgnoreSabbath = False,
    ) -> None:
        """Process one ready DESIGN job; live ClaudeLoop use is explicit and capped."""
        Sabbath.sabbath().decline_if_resting("work", ignore=ignore_sabbath)
        with Errors.guard():

            async def _run() -> bool:
                try:
                    return await Main._work_once(
                        project_id, provider, max_turns, max_dollars, ollama_model
                    )
                finally:
                    # A DESIGN session in a container leaves its gate behind otherwise.
                    await EngineContainerLauncher.close_all()
                    await VmEngineLauncher.close_all()

            processed = asyncio.run(_run())
        typer.echo("processed one job" if processed else "no ready job")

    @staticmethod
    def _load_spec(path: Path) -> DesignSpec:
        raw = json.loads(path.read_text())
        return DesignSpec(
            objective=str(raw["objective"]),
            constraints=tuple(
                Constraint(str(item["text"]), ConstraintKind(str(item["kind"])))
                for item in raw.get("constraints", [])
            ),
            non_goals=tuple(str(item) for item in raw.get("non_goals", [])),
            criteria=tuple(AcceptanceCriterion(**item) for item in raw["criteria"]),
            nfrs=tuple(NonFunctionalRequirement(**item) for item in raw.get("nfrs", [])),
            walking_skeleton=str(raw["walking_skeleton"]),
            # An imported spec keeps the topics that were not researched. They come from the ledger
            # when the synthesizer writes a spec, so a spec edited and imported here must carry
            # them through, or the "Research not performed" section would vanish from it.
            research_gaps=tuple(
                ResearchGap(topic=str(item["topic"]), reason=str(item["reason"]))
                for item in raw.get("research_gaps", [])
            ),
        )

    @staticmethod
    @design_app.command("skip")
    def skip_design(
        project_id: UUID,
        check: Annotated[
            list[str] | None,
            typer.Option("--check", help="A command that proves the work; repeatable."),
        ] = None,
        plan: Annotated[
            Path | None,
            typer.Option("--plan", help="Your own work plan, as for `vibey new --plan`."),
        ] = None,
        dry_run: Annotated[
            bool,
            typer.Option("--dry-run", help="Say what would be built and stopped; change nothing."),
        ] = False,
        by: Annotated[
            str | None, typer.Option("--by", help="The name the skip is recorded under.")
        ] = None,
        ignore_sabbath: Main.IgnoreSabbath = False,
    ) -> None:
        """Start BUILD from the intake and the answers so far, without finishing DESIGN."""
        Sabbath.sabbath().decline_if_resting("design skip", ignore=ignore_sabbath)
        if plan is not None and check:
            Main._usage("--plan's items carry their own commands: drop --check")
        with Errors.guard():
            asyncio.run(
                DesignSkipCommand().skip(
                    project_id,
                    checks=tuple(check or ()),
                    plan=plan,
                    dry_run=dry_run,
                    by=by,
                )
            )

    @staticmethod
    @design_app.command("accept")
    def accept_design(
        project_id: UUID,
        spec_json: Annotated[Path | None, typer.Option("--spec-json")] = None,
        visual: Annotated[
            bool,
            typer.Option(
                "--visual/--no-visual",
                help="Opt in to the VISUAL_DESIGN interstitial instead of going straight to BUILD.",
            ),
        ] = False,
    ) -> None:
        """Accept the synthesized spec, optionally importing JSON first.

        The visual-design choice is explicit and never defaults to yes: pass
        --visual to enter VISUAL_DESIGN, or omit it (or pass --no-visual) to
        decline and go straight to BUILD.
        """

        async def accept() -> tuple[Path, StoredPhase]:
            async with CliComposition.current().open_app() as resources:
                project = await resources.projects.get(project_id)
                if project is None:
                    raise UnknownProject(f"unknown project {project_id}")
                if spec_json is not None:
                    await resources.design_specs.save(
                        project_id, project.cycle, Main._load_spec(spec_json)
                    )
                accepted = await DesignAcceptanceService(
                    projects=resources.projects,
                    ledger=resources.design_ledger,
                    specs=resources.design_specs,
                    jobs=resources.jobs,
                    clock=SystemClock(),
                ).accept(
                    project_id,
                    visual_choice=VisualDecision.OPTED_IN if visual else VisualDecision.DECLINED,
                )
                return accepted.repo_path, accepted.phase

        with Errors.guard():
            repo_path, phase = asyncio.run(accept())
        typer.echo(
            f"accepted design for {project_id}; entered {phase.value}; context under {repo_path}"
        )

    @staticmethod
    @visual_app.callback(invoke_without_command=True)
    def visual(ctx: typer.Context) -> None:
        """Settle the VISUAL_DESIGN interstitial via subcommands."""
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    async def _settle_visual(project_id: UUID, decision: VisualDecision) -> StoredPhase:
        async with CliComposition.current().open_app() as resources:
            settled = await VisualAcceptanceService(
                projects=resources.projects,
                ledger=resources.design_ledger,
                inventories=resources.visual_inventories,
                assets=BootstrapSupport.visual_asset_evidence(resources),
                jobs=resources.jobs,
                clock=SystemClock(),
            ).settle(project_id, decision=decision)
            return settled.phase

    @staticmethod
    @visual_app.command("accept")
    def accept_visual(project_id: UUID) -> None:
        """Accept the reviewed visual plan and enter BUILD."""
        with Errors.guard():
            phase = asyncio.run(Main._settle_visual(project_id, VisualDecision.ACCEPTED))
        typer.echo(f"accepted visual design for {project_id}; entered {phase.value}")

    @staticmethod
    @visual_app.command("waive")
    def waive_visual(project_id: UUID) -> None:
        """Explicitly waive the visual plan (inventory must still be complete) and enter BUILD."""
        with Errors.guard():
            phase = asyncio.run(Main._settle_visual(project_id, VisualDecision.WAIVED))
        typer.echo(f"waived visual design for {project_id}; entered {phase.value}")

    @staticmethod
    def _on_a_terminal() -> bool:
        """Whether a person is at this terminal: input and output are both one.

        Module-level, beside `watch` (its one caller), as a seam: the test runner's streams are
        never a terminal, and a test that wants either answer substitutes this by name (a method
        on a class would only add an object to build for one line)."""
        return sys.stdin.isatty() and sys.stdout.isatty()

    @staticmethod
    @app.command("watch")
    def watch_dashboard(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
        replay: Annotated[
            bool, typer.Option("--replay", help="Replay historical ledger events")
        ] = False,
        speed: Annotated[float, typer.Option("--speed", help="Playback speed multiplier")] = 1.0,
    ) -> None:
        """Live dashboard monitoring current phase, queue, circuits, worktrees, and ledger tail.

        Needs a terminal. Piped or redirected it prints the one snapshot `vibey status` prints
        and exits, so a script or an agent gets text, not a screen takeover."""
        on_a_terminal = CliComposition.current().on_a_terminal or Main._on_a_terminal
        if not on_a_terminal():
            if replay:
                typer.echo(
                    "--replay plays the ledger back on a terminal screen; run it in one.", err=True
                )
                raise typer.Exit(Errors.EXIT_USAGE)
            typer.echo(
                "not a terminal, so this prints one snapshot instead of the live dashboard; "
                "`vibey status --json` is the machine form.",
                err=True,
            )
            Main.status(project_id, as_json=False)
            return
        from vibey.tui.engine.controllers.dashboard import Dashboard
        from vibey.tui.engine.models.dashboard_state import DashboardState

        async def run_dashboard() -> None:
            async with CliComposition.current().open_app() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    project = latest
                else:
                    proj = await resources.projects.get(target_id)
                    if proj is None:
                        typer.echo(f"unknown project {target_id}")
                        raise typer.Exit(1)
                    project = proj

                if replay:
                    events = await resources.ledger.all_for_project(project.project_id)
                    states = Dashboard.build_replay_states(project, events)
                    replay_app = CliComposition.current().replay_app(
                        states=states, playback_speed_hz=speed
                    )
                    await replay_app.run_async()
                else:
                    health_repo = resources.engine_health_repo
                    initial_state = await Dashboard.fetch_dashboard_state(
                        projects=resources.projects,
                        jobs=resources.jobs,
                        health=health_repo,
                        ledger=resources.ledger,
                        project_id=project.project_id,
                        observed_at=resources.clock.now(),
                    )

                    async def _fetch_state() -> DashboardState:
                        return await Dashboard.fetch_dashboard_state(
                            projects=resources.projects,
                            jobs=resources.jobs,
                            health=health_repo,
                            ledger=resources.ledger,
                            project_id=project.project_id,
                            observed_at=resources.clock.now(),
                        )

                    tui_app = CliComposition.current().dashboard_app(
                        initial_state=initial_state,
                        state_fetcher=_fetch_state,
                    )
                    await tui_app.run_async()

        asyncio.run(run_dashboard())

    @staticmethod
    @app.command("recover")
    def recover(
        project_id: Annotated[
            UUID | None, typer.Option("--project", help="Optional project ID to recover")
        ] = None,
        all_projects: Annotated[
            bool, typer.Option("--all", help="Recover jobs for all projects")
        ] = False,
        stop_workers_first: Annotated[
            bool,
            typer.Option(
                "--stop-workers",
                help=(
                    "First stop the `vibey worker` processes this user is running, and what each "
                    "started: SIGTERM, then SIGKILL after --grace. With --project, only that "
                    "project's workers (`vibey worker --project ID`); a worker that serves every "
                    "project is left running and named, and the jobs are then not reset, because "
                    "it may hold one (add --include-shared to stop it too). A live worker holds its "
                    "leases, so the jobs are only reset once none is left. The processes are "
                    "listed first."
                ),
            ),
        ] = False,
        include_shared: Annotated[
            bool,
            typer.Option(
                "--include-shared",
                help="With --project and --stop-workers: also stop the workers that serve every "
                "project (--all-projects) or none in particular.",
            ),
        ] = False,
        grace: Annotated[
            float,
            typer.Option(
                "--grace",
                min=0.0,
                help="Seconds --stop-workers waits after SIGTERM before it uses SIGKILL.",
            ),
        ] = WorkerProcesses.DEFAULT_GRACE_SECONDS,
        dry_run: Annotated[
            bool,
            typer.Option(
                "--dry-run",
                help="Change nothing: list what --stop-workers would stop and count the jobs "
                "that would be reset.",
            ),
        ] = False,
    ) -> None:
        """Recover stuck leased jobs, setting them back to ready state."""

        async def run_recover() -> None:
            if not project_id and not all_projects:
                typer.echo("Must specify either --project <id> or --all")
                raise typer.Exit(1)

            if stop_workers_first and not Recover.stop_workers(
                (CliComposition.current().worker_stopper or WorkerStopper)(),
                grace_seconds=grace,
                dry_run=dry_run,
                project_id=None if all_projects or project_id is None else str(project_id),
                include_shared=include_shared,
                shared_blocks=True,
            ):
                raise typer.Exit(1)

            async with CliComposition.current().open_app() as resources:
                scope = None if all_projects else project_id
                if dry_run:
                    count = await resources.jobs.count_leased(scope)
                    typer.echo(f"would recover {count} stuck job(s)")
                    return
                count = await resources.jobs.recover_leased(scope)
                typer.echo(f"Recovered {count} stuck job(s).")

        asyncio.run(run_recover())

    UP: UpCommandInterface = UpCommand(
        database_url=BootstrapSupport.database_url,
        probe=PostgresReachability(),
        postgres=PostgresLocalService(),
        hub=HubEngine.hub_engine(),
        stopper=WorkerStopper(),
        launcher=WorkerLauncher(executable=WorkerLauncher.default_executable()),
        default_log=WorkerLauncher.default_shared_log,
        loop_step=LoopUpStep(
            launcher=WorkerLauncher(executable=WorkerLauncher.default_executable()),
            log_dir=lambda: WorkerLauncher.default_shared_log().parent,
        ),
    )

    """The command `vibey up` runs."""

    @staticmethod
    @app.command("up", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
    def up(
        ctx: typer.Context,
        timeout: Annotated[
            float, typer.Option("--timeout", help="Seconds to wait for each service to come up.")
        ] = 20.0,
        install_postgres: Annotated[
            bool,
            typer.Option(
                "--install-postgres",
                help="If the database is not reachable, install and start a local PostgreSQL first "
                "(what `vibey install --postgres` does), then check again.",
            ),
        ] = False,
        hub: Annotated[bool, typer.Option("--hub/--no-hub", help="Start the hub.")] = True,
        worker: Annotated[
            bool,
            typer.Option(
                "--worker/--no-worker", help="Start one worker that serves every project."
            ),
        ] = True,
        loops: Annotated[
            bool,
            typer.Option(
                "--loops/--no-loops",
                help="In service mode, start the loop services the install needs.",
            ),
        ] = True,
        log: Annotated[
            Path | None,
            typer.Option(
                "--log",
                help="Where the started worker's output is appended. Default: "
                "$XDG_STATE_HOME/vibey/worker.log.",
            ),
        ] = None,
        dry_run: Annotated[
            bool,
            typer.Option("--dry-run", help="Start and install nothing: say what would be done."),
        ] = False,
    ) -> None:
        """Bring vibey up: check the database, start the hub and one worker for every project.

        Each step is skipped when it is already done: a hub that runs and a worker serving every
        project are left alone. The database is `VIBEY_PG_URL` and is never guessed. Everything
        after `--` is passed to the worker (for example `-- --engines claudeloop`).
        """
        with Errors.guard():
            Main.UP.run(
                timeout=timeout,
                install_postgres=install_postgres,
                hub=hub,
                worker=worker,
                loops=loops,
                worker_args=tuple(ctx.args),
                log=log,
                dry_run=dry_run,
            )

    @staticmethod
    @app.command(
        "retry",
        context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
    )
    def retry(
        ctx: typer.Context,
        project_id: UUID,
        max_attempts: Annotated[
            int,
            typer.Option(
                "--max-attempts",
                min=1,
                help="Attempts to grant on each of the project's exhausted-attempts gates.",
            ),
        ] = RetryCommand.DEFAULT_MAX_ATTEMPTS,
        keep_workers: Annotated[
            bool,
            typer.Option(
                "--keep-workers",
                help="Do not stop this project's running workers first. Workers that serve every project are never stopped by retry.",
            ),
        ] = False,
        start_worker: Annotated[
            bool,
            typer.Option(
                "--start-worker",
                help="Then start `vibey worker --project PROJECT` detached, with every argument "
                "after `--` passed to it (for example `-- --engines gptossloop --auto-answer`).",
            ),
        ] = False,
        log: Annotated[
            Path | None,
            typer.Option(
                "--log",
                help="Where the started worker's output is appended. Default: "
                "$XDG_STATE_HOME/vibey/worker-<project>.log.",
            ),
        ] = None,
        grace: Annotated[
            float,
            typer.Option(
                "--grace",
                min=0.0,
                help="Seconds to wait after SIGTERM before a worker is sent SIGKILL.",
            ),
        ] = WorkerProcesses.DEFAULT_GRACE_SECONDS,
        dry_run: Annotated[
            bool,
            typer.Option("--dry-run", help="Change nothing: say what each step would do."),
        ] = False,
    ) -> None:
        """Get a stalled project moving again: stop old workers, grant attempts, start a worker.

        One command for what took `recover --stop-workers`, `gates`, `answer --raw
        '{"max_attempts": N}'` and a worker restart. Only `attempts_exhausted` gates are
        answered; any other open gate is a decision and is only named.
        """
        with Errors.guard():
            asyncio.run(
                RetryCommand.retry().run(
                    project_id,
                    max_attempts=max_attempts,
                    keep_workers=keep_workers,
                    start_worker=start_worker,
                    worker_args=tuple(ctx.args),
                    log=log,
                    grace_seconds=grace,
                    dry_run=dry_run,
                )
            )

    @staticmethod
    @app.command("status")
    def status(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
        as_json: Annotated[bool, typer.Option("--json", help="Output status as JSON")] = False,
    ) -> None:
        """Show status of the project, queue, and engine circuits."""
        from vibey.tui.engine.controllers.dashboard import Dashboard

        async def get_status() -> None:
            async with CliComposition.current().open_reader() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    target_id = latest.project_id

                health_repo = resources.engine_health_repo
                state = await Dashboard.fetch_dashboard_state(
                    projects=resources.projects,
                    jobs=resources.jobs,
                    health=health_repo,
                    ledger=resources.ledger,
                    project_id=target_id,
                    observed_at=resources.clock.now(),
                )

                if as_json:
                    typer.echo(
                        json.dumps(StatusPresenter.status_presenter().document(state), indent=2)
                    )
                else:
                    vis = f" | Visual: {state.visual_decision}" if state.visual_decision else ""
                    dep = (
                        f" | Deploy: {state.deployment_decision}"
                        if state.deployment_decision
                        else ""
                    )
                    typer.echo(f"Project: {state.project_name} ({state.project_id})")
                    typer.echo(
                        f"Phase: {state.phase_label} | Cycle: {state.cycle}/{state.max_cycles}{vis}{dep}"
                    )
                    typer.echo(f"Repo: {state.repo_path}")
                    typer.echo(f"Status: {state.status_line}")
                    typer.echo("\nQueue Depth:")
                    for k, v in state.queue_depth.items():
                        typer.echo(f"  {k.name if isinstance(k, JobState) else k.value}: {v}")
                    typer.echo("\nCircuits:")
                    if not state.circuits:
                        typer.echo("  (no engines recorded)")
                    else:
                        for c in state.circuits:
                            st = c.circuit.value if hasattr(c.circuit, "value") else str(c.circuit)
                            summary = (
                                f"{c.engine_id}: {st} "
                                f"(fails={c.consecutive_fail}, cost=${c.cost_usd_cycle:.2f})"
                            )
                            typer.echo(f"  {summary}")

        asyncio.run(get_status())

    @staticmethod
    @app.command("engines")
    def engines(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help='Print JSON instead: {"project_id": ..., "engines": [...]}, the same '
                "per-engine facts `vibey status --json` carries under `circuits`.",
            ),
        ] = False,
        traceback: Main.RawErrors = False,
    ) -> None:
        """Show engine health, circuit breakers, and selection metrics."""
        with Errors.guarded(traceback=traceback):
            asyncio.run(Engines.engines().run(project_id, as_json=as_json))

    app.add_typer(InputsCommands.inputs_app, name="inputs")

    loops_app = typer.Typer(name="loops", invoke_without_command=True)

    app.add_typer(loops_app, name="loops")

    loops_app.add_typer(LoopsBundle.marketplace_app, name="marketplace")

    loops_app.add_typer(LoopsBundle.plugin_app, name="plugin")

    loops_app.add_typer(LoopsBundle.mcp_app, name="mcp")

    loops_app.add_typer(LoopsBundle.skills_app, name="skills")

    loops_app.add_typer(LoopsBundle.snapshots_app, name="snapshots")

    @staticmethod
    @loops_app.callback(invoke_without_command=True)
    def loops(
        ctx: typer.Context,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print the full JSON document instead: every engine's efforts, "
                "capabilities, run, control and event facts, and environment names.",
            ),
        ] = False,
    ) -> None:
        """List the two loops, their engines at every effort, and what each engine can do.

        Needs no database and no network: the local switches are read as `vibey doctor`
        reads them, from the environment and then ./vibey.toml. The subcommands manage what
        every loop is given (marketplaces, plugins, MCP servers, skills), in your own
        vibey.toml only.
        """
        if ctx.invoked_subcommand is None:
            with Errors.guard():
                Loops.loops().run(as_json=as_json)

    @staticmethod
    @app.command("models")
    def models(
        as_json: Annotated[
            bool,
            typer.Option("--json", help="Print the same facts as JSON, for a program."),
        ] = False,
        default_tag: Annotated[
            bool,
            typer.Option(
                "--default-tag",
                help="Print only the tag the local loop runs here (after VIBEY_OLLAMA_MODEL and "
                "VIBEY_SOVEREIGN_MODEL): the one `vibey install --model` pulls.",
            ),
        ] = False,
    ) -> None:
        """List the local model families and what the Ollama here says each model can do.

        The families need no network. The installed models come from the Ollama at
        VIBEY_OLLAMA_URL, with the capabilities Ollama itself reports; no Ollama is reported,
        not fatal.
        """
        if default_tag:
            typer.echo(Models.models().default_tag())
            return
        with Errors.guard():
            Models.models().run(as_json=as_json)

    @staticmethod
    @app.command("cost")
    def cost(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print JSON instead: the caps, the cycle's spend and whether a cap is "
                "reached (as `vibey budget show --json` has them), and each engine's BUILD spend "
                "across all cycles.",
            ),
        ] = False,
        traceback: Main.RawErrors = False,
    ) -> None:
        """Show the cycle's spend against the caps the budget brake enforces."""
        with Errors.guarded(traceback=traceback):
            asyncio.run(Cost.cost().run(project_id, as_json=as_json))

    @staticmethod
    @ledger_app.callback(invoke_without_command=True)
    def ledger(ctx: typer.Context) -> None:
        """Inspect the append-only event ledger."""
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    @ledger_app.command("show")
    def ledger_show(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
        limit: Annotated[int, typer.Option("--limit", "-n", min=1)] = 50,
        phase: Annotated[str | None, typer.Option("--phase")] = None,
        kind: Annotated[str | None, typer.Option("--kind")] = None,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help='Print JSON instead: {"project_id": ..., "events": [...]}, oldest first, '
                "every field of each event (the shape `vibey ledger search --json` uses).",
            ),
        ] = False,
    ) -> None:
        """Show the append-only event ledger history."""
        # `--kind` reads a label the way `ledger search --kind` does, from the same
        # resolver: a known kind by value or name, any case; anything else matched
        # exactly as written, so a kind a newer vibey recorded is still findable
        # from this one (vibey#275).
        wanted: LedgerEventKind | None = None
        if kind is not None:
            try:
                wanted = LedgerQuery.event_kinds().resolve(kind)
            except InvalidLedgerQuery as exc:
                raise typer.BadParameter(str(exc)) from exc
            for note in LedgerSearchSupport.presenter().kind_notes((wanted,)):
                typer.echo(note, err=True)

        async def show_events() -> None:
            async with CliComposition.current().open_reader() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo(
                            "no projects found; create one with `vibey new` first", err=as_json
                        )
                        raise typer.Exit(1)
                    target_id = latest.project_id

                events = await resources.ledger.all_for_project(target_id)
                if phase is not None:
                    # A phase a newer vibey wrote (vibey#287) has only its stored text,
                    # so it matches by value; a member matches by value or by name.
                    events = tuple(
                        e
                        for e in events
                        if e.phase.value.lower() == phase.lower()
                        or (isinstance(e.phase, Phase) and e.phase.name.lower() == phase.lower())
                    )
                if wanted is not None:
                    events = tuple(e for e in events if e.kind == wanted)

                displayed = events[-limit:] if len(events) > limit else events
                if as_json:
                    typer.echo(LedgerSearchSupport.presenter().events_json(target_id, displayed))
                    return
                for e in displayed:
                    ts = e.produced_at.strftime("%Y-%m-%d %H:%M:%S")
                    eng = f" [{e.engine_id.value}]" if e.engine_id else ""
                    shown = e.phase.name if isinstance(e.phase, Phase) else e.phase.value
                    typer.echo(f"#{e.seq:<4} {ts} [{shown}] {e.kind.value}{eng}")

        asyncio.run(show_events())

    @staticmethod
    @deploy_app.callback(invoke_without_command=True)
    def deploy(ctx: typer.Context) -> None:
        """Manage and inspect Phase ④, ⑤, ⑥ deployments."""
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    @deploy_app.command("start")
    def deploy_start(
        project_id: Annotated[UUID, typer.Argument(help="A finished or new project")],
        by: Annotated[
            str | None,
            typer.Option("--by", help="Who is opting in; recorded on the ledger"),
        ] = None,
    ) -> None:
        """Deploy a project that finished without deploying: you are opting in (ADR-0146)."""

        async def start() -> None:
            async with CliComposition.current().open_app() as resources:
                account = ProcessCaller().current().name
                await resources.deployment_starts.start(
                    project_id, by=(by or "").strip() or account
                )

        with Errors.guard():
            asyncio.run(start())
        typer.echo(f"deployment started for {project_id}\n{Main._deploy_next(project_id)}")

    @staticmethod
    def _deploy_next(project_id: UUID | str) -> str:
        """What to run next, and what deployment does not do yet (10.f)."""
        return (
            f"next: vibey worker --project {project_id}\n"
            "it interviews you, then waits for your consent before changing anything; "
            "deployment is simulated unless the worker runs with --cloud cli, and it ships "
            "a stock image, not your project's code"
        )

    @staticmethod
    @deploy_app.command("status")
    def deploy_status(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
    ) -> None:
        """Show deployment status, active phase, live endpoints, and verification state."""

        async def show_status() -> None:
            async with CliComposition.current().open_app() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    project = latest
                else:
                    proj = await resources.projects.get(target_id)
                    if proj is None:
                        typer.echo(f"unknown project {target_id}")
                        raise typer.Exit(1)
                    project = proj

                events = await resources.ledger.all_for_project(project.project_id)
                dep_events = [
                    e
                    for e in events
                    if e.kind == EventKind.ARTIFACT_PRODUCED
                    and e.payload.get("artifact_type") == "deployment_verification"
                ]
                endpoint = "(none)"
                if dep_events:
                    outputs = dep_events[-1].payload.get("outputs", {})
                    if isinstance(outputs, dict) and "endpoint" in outputs:
                        endpoint = str(outputs["endpoint"])

                typer.echo(f"Project:    {project.name} ({project.project_id})")
                phase_label = (
                    project.phase.name if isinstance(project.phase, Phase) else project.phase.value
                )
                typer.echo(f"Phase:      {phase_label}")
                typer.echo(f"Cycle:      {project.cycle}/{project.max_cycles}")
                # 10.f: with no stored [deploy] table, say the target is a default rather
                # than print it as if a person had declared it.
                if Main._names_a_target(project.config.get("deploy")):
                    deploy = DeployConfig.from_mapping(project.config)
                    # A paid declaration is named beside the cloud it reached (ADR-0042).
                    target = deploy.declaration_note or deploy.target
                else:
                    target = (
                        f"{DeployConfig().target} (default; this project stored no [deploy] table)"
                    )
                typer.echo(f"Target:     {target}")
                typer.echo(f"Endpoint:   {endpoint}")

        with Errors.guard():
            asyncio.run(show_status())

    @staticmethod
    @deploy_app.command("inspect")
    def deploy_inspect(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
    ) -> None:
        """Inspect the active DeploymentSpec, scope digest, and topology configuration."""

        async def show_inspect() -> None:
            async with CliComposition.current().open_app() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    project = latest
                else:
                    proj = await resources.projects.get(target_id)
                    if proj is None:
                        typer.echo(f"unknown project {target_id}")
                        raise typer.Exit(1)
                    project = proj

                events = await resources.ledger.all_for_project(project.project_id)
                spec_events = [
                    e
                    for e in events
                    if e.kind == EventKind.DECISION_RECORDED
                    and e.payload.get("decision") == "deployment_spec_accepted"
                ]

                spec_id = "default"
                scope_digest = "none"
                budget = "$100.00"
                if spec_events:
                    p = spec_events[-1].payload
                    spec_id = str(p.get("spec_id", spec_id))
                    scope_digest = str(p.get("scope_digest", scope_digest))
                    mb = p.get("monthly_budget", 100.0)
                    budget = f"${float(str(mb)):.2f}"

                typer.echo("Deployment Spec Inspection:")
                typer.echo(f"  • spec_id:        {spec_id}")
                typer.echo(f"  • scope_digest:   {scope_digest}")
                typer.echo(f"  • monthly_budget: {budget}")

        asyncio.run(show_inspect())

    @staticmethod
    @deploy_app.command("plan")
    def deploy_plan(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
    ) -> None:
        """Queue a plan evaluation for the deployment spec, and show the newest one a worker has recorded."""

        async def run_plan() -> None:
            async with CliComposition.current().open_app() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    project = latest
                else:
                    proj = await resources.projects.get(target_id)
                    if proj is None:
                        typer.echo(f"unknown project {target_id}")
                        raise typer.Exit(1)
                    project = proj

                requests = DeploymentControlRequests(
                    projects=resources.projects,
                    jobs=resources.jobs,
                    ledger=resources.ledger,
                    spec_provider=FileDeploymentStateRepository(Path(project.repo_path)).load_spec,
                )
                request = await requests.request_plan(project.project_id)
                plan = await requests.latest_plan(project.project_id, request.job_id)
                for line in DeployPlanPresenter().lines(project.name, request.job_id, plan):
                    typer.echo(line)

        with Errors.guard():
            asyncio.run(run_plan())

    @staticmethod
    @deploy_app.command("cancel")
    def deploy_cancel(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
    ) -> None:
        """Queue the cancellation of this project's deployment (ADR-0013: any deployment phase may be abandoned)."""

        async def run_cancel() -> None:
            async with CliComposition.current().open_app() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    project = latest
                else:
                    proj = await resources.projects.get(target_id)
                    if proj is None:
                        typer.echo(f"unknown project {target_id}")
                        raise typer.Exit(1)
                    project = proj

                requests = DeploymentControlRequests(
                    projects=resources.projects,
                    jobs=resources.jobs,
                    ledger=resources.ledger,
                    spec_provider=FileDeploymentStateRepository(Path(project.repo_path)).load_spec,
                )
                request = await requests.request_cancel(project.project_id)
                typer.echo(
                    f"cancel requested for {project.name}: job {request.job_id} "
                    f"(deploy.cancel, phase {request.phase.value})"
                )
                typer.echo(
                    "A worker abandons the deployment and releases its resources under the "
                    "recorded consent; if it cannot, it parks a gate that 'vibey status' lists."
                )

        with Errors.guard():
            asyncio.run(run_cancel())

    @staticmethod
    @deploy_app.command("rollback")
    def deploy_rollback(
        project_id: Annotated[UUID | None, typer.Argument(help="Optional project ID")] = None,
    ) -> None:
        """Queue a rollback to the last earlier verified deployment state (DEPLOY_REVIEW only)."""

        async def run_rollback() -> None:
            async with CliComposition.current().open_app() as resources:
                target_id = project_id
                if target_id is None:
                    latest = await resources.projects.get_latest()
                    if latest is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    project = latest
                else:
                    proj = await resources.projects.get(target_id)
                    if proj is None:
                        typer.echo(f"unknown project {target_id}")
                        raise typer.Exit(1)
                    project = proj

                requests = DeploymentControlRequests(
                    projects=resources.projects,
                    jobs=resources.jobs,
                    ledger=resources.ledger,
                    spec_provider=FileDeploymentStateRepository(Path(project.repo_path)).load_spec,
                )
                request = await requests.request_rollback(project.project_id)
                digest = request.subject.removeprefix("rollback:")[:12]
                typer.echo(
                    f"rollback requested for {project.name}: job {request.job_id} "
                    f"(deploy.rollback, from spec digest {digest})"
                )
                typer.echo(
                    "A worker re-applies the last earlier verified state; if there is none, or "
                    "the recorded consent does not cover it, it parks a gate that 'vibey status' "
                    "lists."
                )

        with Errors.guard():
            asyncio.run(run_rollback())

    @staticmethod
    @app.command("install")
    def install(
        postgres: Annotated[
            bool,
            typer.Option(
                "--postgres",
                help=(
                    f"Install and start local PostgreSQL {Postgres.POSTGRES_MIN_MAJOR}+ "
                    "using the host package manager"
                ),
            ),
        ] = False,
        database: Annotated[
            bool,
            typer.Option(
                "--database",
                help="Make the database and its owner and application roles on the local "
                "PostgreSQL, keep their passwords in ~/.pgpass, migrate, and print the "
                "VIBEY_PG_URL to keep",
            ),
        ] = False,
        model: Annotated[
            bool,
            typer.Option(
                "--model",
                help="Pull the model the local loop runs (`vibey models --default-tag`) into the "
                "Ollama at VIBEY_OLLAMA_URL, unless it is there",
            ),
        ] = False,
        db_name: Annotated[
            str,
            typer.Option("--db-name", rich_help_panel="Database", help="The database's name"),
        ] = LocalInstallCommand.DEFAULT_DATABASE,
        owner_role: Annotated[
            str,
            typer.Option(
                "--owner-role",
                rich_help_panel="Database",
                help="The role that owns the schema and runs `vibey migrate`",
            ),
        ] = LocalInstallCommand.DEFAULT_OWNER_ROLE,
        app_role: Annotated[
            str,
            typer.Option(
                "--app-role",
                rich_help_panel="Database",
                help="The role every other vibey command connects as (VIBEY_PG_URL)",
            ),
        ] = LocalInstallCommand.DEFAULT_APP_ROLE,
        admin_user: Annotated[
            str | None,
            typer.Option(
                "--admin-user",
                rich_help_panel="Database",
                help="The account that administers the local PostgreSQL (default: you with "
                "Homebrew, postgres through sudo with pacman, apt-get or dnf)",
            ),
        ] = None,
        wait_seconds: Annotated[
            float,
            typer.Option(
                "--wait-seconds",
                min=0,
                rich_help_panel="Model",
                help="How long to wait for Ollama to answer before giving up",
            ),
        ] = OllamaPull.DEFAULT_WAIT_SECONDS,
        only: Annotated[
            list[str] | None,
            typer.Option(
                "--only",
                rich_help_panel="Local stack",
                help="Install only this dependency or group (repeatable)",
            ),
        ] = None,
        with_: Annotated[
            list[str] | None,
            typer.Option("--with", rich_help_panel="Local stack", help=InstallCommand.with_help()),
        ] = None,
        ollama: Annotated[
            bool,
            typer.Option(
                "--ollama",
                rich_help_panel="Local stack",
                help="Same as --only ollama --only model",
            ),
        ] = False,
        rabbitmq: Annotated[
            bool,
            typer.Option(
                "--rabbitmq", rich_help_panel="Local stack", help="Same as --only rabbitmq"
            ),
        ] = False,
        yes: Annotated[
            bool,
            typer.Option(
                "--yes",
                "-y",
                rich_help_panel="Local stack",
                help="Pull the model without asking",
            ),
        ] = False,
        no_model: Annotated[
            bool,
            typer.Option(
                "--no-model",
                rich_help_panel="Local stack",
                help="Do not pull the local model",
            ),
        ] = False,
        model_name: Annotated[
            str | None,
            typer.Option(
                "--model-name",
                rich_help_panel="Local stack",
                help="The model the stack pulls (default: `vibey models --default-tag`)",
            ),
        ] = None,
        check: Annotated[
            bool,
            typer.Option(
                "--check",
                rich_help_panel="Local stack",
                help="Report each dependency; install nothing",
            ),
        ] = False,
    ) -> None:
        """Install what vibey needs on this machine (Arch Linux, Fedora or macOS).

        With no target it installs the default local stack and asks before pulling the model.
        `--only`, `--with` and the aliases narrow or extend it; `--check` installs nothing.

        `--postgres`, `--database` and `--model` are the steps `scripts/install.sh --full` runs.
        With several, they run in the order PostgreSQL, database, model, and the first that fails
        stops the rest (exit 1). `--database` and `--model` do not mix with the stack flags.
        """
        stack = bool(only or with_ or ollama or rabbitmq or yes or no_model or check)
        stack = stack or model_name is not None
        if stack and (database or model):
            typer.echo(
                "`--database` and `--model` do not combine with the local-stack options; "
                "run them separately",
                err=True,
            )
            raise typer.Exit(Errors.EXIT_USAGE)
        if stack or not (postgres or database or model):
            names = [*(only or [])]
            names += ["postgres"] if postgres else []
            names += ["ollama", "model"] if ollama else []
            names += ["rabbitmq"] if rabbitmq else []
            lines, code = InstallCommand(CliComposition.current().local_stack).run(
                only=tuple(names),
                extra=tuple(with_ or ()),
                no_model=no_model,
                model=model_name,
                yes=yes,
                check=check,
            )
            for line in lines:
                typer.echo(line)
            if code:
                raise typer.Exit(code)
            return

        if postgres:
            service = CliComposition.current().postgres_local()
            result = service.install()
            typer.echo(Main._postgres_status_line(result.status))
            typer.echo(result.detail)
            if not result.ok:
                raise typer.Exit(1)
            if not database:
                typer.echo(
                    "Next: `vibey install --database` makes the database and its roles, and "
                    "prints the VIBEY_PG_URL to keep"
                )
        if database:
            code = LocalInstallCommand.local_install().database(
                db_name=db_name, owner_role=owner_role, app_role=app_role, admin_user=admin_user
            )
            if code:
                raise typer.Exit(code)
        if model:
            code = LocalInstallCommand.local_install().model(wait_seconds=wait_seconds)
            if code:
                raise typer.Exit(code)

    @staticmethod
    @app.command("doctor")
    def doctor(
        conformance: Annotated[
            bool, typer.Option("--conformance", help="Run the 9-check conformance suite")
        ] = False,
        engine: Annotated[
            str | None,
            typer.Option("--engine", help="Specific engine to check (default: all installed)"),
        ] = None,
        record: Annotated[
            bool,
            typer.Option(
                "--record",
                rich_help_panel="Recording",
                help="Persist preflight (and conformance, with --conformance) to engine_health",
            ),
        ] = False,
        record_project: Annotated[
            UUID | None,
            typer.Option(
                "--project",
                rich_help_panel="Recording",
                help="Project to record health for (default: latest)",
            ),
        ] = None,
        cluster: Annotated[
            bool,
            typer.Option(
                "--cluster",
                rich_help_panel="In-cluster preflight",
                help="In-cluster preflight instead: DSN, workspace, secrets, database, migrations",
            ),
        ] = False,
        worker_engines: Annotated[
            str | None,
            typer.Option(
                "--engines",
                rich_help_panel="In-cluster preflight",
                help="With --cluster: the worker's --engines allow-list (chart worker.engines); "
                "engine-auth requires exactly these",
            ),
        ] = None,
        worker_provider: Annotated[
            str | None,
            typer.Option(
                "--provider",
                rich_help_panel="In-cluster preflight",
                help="With --cluster: the worker's --provider (chart worker.provider)",
            ),
        ] = None,
        install_postgres: Annotated[
            bool,
            typer.Option(
                "--install-postgres",
                help="Install and start local PostgreSQL when it is missing or stopped",
            ),
        ] = False,
        sovereign_fit: Annotated[
            bool,
            typer.Option(
                "--sovereign-fit",
                rich_help_panel="Capacity probe",
                help="Run and persist the portable GPT-OSS capacity probe",
            ),
        ] = False,
        fit_output: Annotated[
            Path | None,
            typer.Option(
                "--fit-output",
                rich_help_panel="Capacity probe",
                help="Fit JSON path (default: local state directory)",
            ),
        ] = None,
        as_json: Annotated[
            bool,
            typer.Option(
                "--json",
                help="Print one JSON document instead of lines; changes the output, not what runs",
            ),
        ] = False,
    ) -> None:
        """Check local PostgreSQL, engine health, auth status, and conformance."""
        from vibey.application.engine.services.conformance import Conformance
        from vibey.infrastructure.engine.services.classify_support import ClassifySupport
        from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
            ClaudeloopLocalDescriptors,
        )
        from vibey.infrastructure.engine.services.conformance_window import ConformanceWindow
        from vibey.infrastructure.engine.services.local_endpoint_environment import (
            LocalEndpointEnvironment,
        )

        out: DoctorOutputInterface = (
            JsonDoctorOutput(cluster=cluster) if as_json else TextDoctorOutput()
        )
        if cluster and install_postgres:
            out.error("--install-postgres applies only to the local doctor")
            raise typer.Exit(Errors.EXIT_USAGE)

        run_dir_poll_seconds = Conformance.DEFAULT_RUN_DIR_POLL_SECONDS
        if conformance:
            try:
                declared_poll_seconds = ConformanceWindow.conformance_poll_seconds(os.environ)
            except ValueError as exc:
                out.error(str(exc))
                raise typer.Exit(Errors.EXIT_USAGE) from exc
            if declared_poll_seconds is not None:
                run_dir_poll_seconds = declared_poll_seconds

        if cluster:
            postgres_status = None
        else:
            postgres_service = CliComposition.current().postgres_local()
            postgres_status = (
                postgres_service.install().status if install_postgres else postgres_service.status()
            )

        async def run_doctor() -> None:
            import tempfile
            from uuid import uuid4

            local_postgres_status = cast(PostgresStatus, postgres_status)
            # The worker runs every local engine that is switched on; without this the
            # health check was the one place that could not see them, so the engine the
            # operator is actually depending on stayed invisible unless they knew to ask
            # for it by name. A preferred path you cannot inspect is not a preferred path.
            # The same resolver builds claudeloop-local from its configured profile and
            # gives each local runner the endpoint the worker would, so doctor probes what runs.
            local = Main._local_engines_from_toml()
            for notice in local.notices:
                out.note(notice)
            endpoint = LocalEndpointEnvironment(os.environ)
            if engine is not None:
                from vibey.domain.engine.models.engine_id import EngineId
                from vibey.domain.engine.services.engine import Engine

                try:
                    eids = [EngineId(engine)]
                except ValueError as exc:
                    out.error(f"Unknown engine: {engine}{Engine.RETIRED_ENGINES.get(engine, '')}")
                    raise typer.Exit(1) from exc
            else:
                eids = [d.engine_id for d in ClaudeloopLocalDescriptors.DEFAULT_DESCRIPTORS] + list(
                    local.enabled_engines
                )

            all_ok = True

            if sovereign_fit:
                output = fit_output or (
                    Path.home() / ".local" / "state" / "vibey" / "sovereign-fit.json"
                )
                output.parent.mkdir(parents=True, exist_ok=True)
                probe = Path(__file__).resolve().parents[5] / "scripts" / "sovereign_probe.py"
                try:
                    probe_result = CliComposition.current().runner.run(
                        (
                            sys.executable,
                            str(probe),
                            "--url",
                            os.environ.get("VIBEY_OLLAMA_URL", "http://127.0.0.1:11434"),
                            "--model",
                            SovereignModel.sovereign_catalog().from_environment(os.environ),
                            "--record",
                            str(output),
                        ),
                        timeout=Main._SOVEREIGN_PROBE_TIMEOUT_SECONDS,
                    )
                except subprocess.TimeoutExpired as exc:
                    probe_result = CommandResult(124, "", str(exc))
                if probe_result.returncode == 0:
                    out.say(f"sovereign fit PASS — recorded {output}")
                else:
                    out.say("sovereign fit FAIL — no measured capacity fit recorded")
                    if probe_result.stderr.strip():
                        out.say(f"  detail: {probe_result.stderr.strip()}")
                    all_ok = False

            record_project_id: UUID | None = None
            # What the probes may see of this environment. With nothing recorded there is no
            # project to declare anything, so the defaults; with --record, the target
            # project's `engine_environment`, because the health written to that project must
            # be measured with what its sessions will receive -- a credential it declares
            # for one engine included.
            engine_environment = EngineEnvironmentPolicy()
            if record:
                async with CliComposition.current().open_app() as resources:
                    if record_project is not None:
                        target = await resources.projects.get(record_project)
                    else:
                        target = await resources.projects.get_latest()
                if target is None:
                    out.error("no projects found; create one with `vibey new` first")
                    raise typer.Exit(1)
                record_project_id = target.project_id
                try:
                    engine_environment = EngineEnvironmentPolicy.from_config(target.config)
                except ValueError as exc:
                    out.error(f"project {record_project_id}: {exc}")
                    raise typer.Exit(Errors.EXIT_USAGE) from exc

            for eid in eids:
                adapter = Main._composed_engine(
                    engine_environment.applied_to(local.adapter(eid, endpoint))
                )
                desc = adapter.descriptor
                preflight = await adapter.preflight()

                out.engine(
                    desc.engine_id.value, preflight.installed, preflight.version, preflight.auth_ok
                )

                if preflight.detail:
                    out.engine_detail(preflight.detail)

                if conformance and preflight.installed:
                    from vibey.domain.engine.models.credits_exhausted import CreditsExhausted

                    capacity_fixtures = [
                        (
                            "credits",
                            ClassifySupport.CREDITS_FIXTURES[desc.engine_id],
                            CreditsExhausted,
                        )
                    ]
                    # Use a unique scratch directory per conformance run to avoid
                    # session-lock collisions in shared state
                    conformance_id = uuid4().hex[:8]
                    unique_worktree = str(
                        Path(tempfile.gettempdir()) / f"vibey-conformance-{conformance_id}"
                    )
                    run_conformance = (
                        CliComposition.current().conformance or Conformance.run_conformance
                    )
                    report = await run_conformance(
                        adapter,
                        capacity_fixtures=capacity_fixtures,
                        trivial_worktree=unique_worktree,
                        run_dir_poll_seconds=run_dir_poll_seconds,
                    )
                    for check in report.checks:
                        out.conformance(check.name, check.ok, check.detail)
                    if not report.ok:
                        all_ok = False

                    if record_project_id is not None:
                        async with CliComposition.current().open_app() as resources:
                            await resources.engine_health_service.update_from_preflight(
                                record_project_id,
                                desc.engine_id,
                                preflight,
                                conformance_ok=report.ok,
                            )
                        out.recorded(desc.engine_id.value, "engine_health")
                elif record_project_id is not None:
                    async with CliComposition.current().open_app() as resources:
                        await resources.engine_health_service.record_preflight(
                            record_project_id, desc.engine_id, preflight
                        )
                    out.recorded(desc.engine_id.value, "preflight")

            out.postgres(local_postgres_status)
            if install_postgres and not local_postgres_status.ready:
                out.postgres_detail(local_postgres_status.detail)
                out.finish(False)
                raise typer.Exit(1)
            # The rest of the local stack (#686): checked, never installed, never a failure.
            out.lines(LocalStackDoctor(CliComposition.current().local_stack).lines())
            # The local sections, one `DoctorChecks` pass in the order they have always printed
            # (cli/doctor_probes.py; `vibey acp`'s bootstrap runs the same checks):
            # - the database: ADR-0055's ledger guard and password-less access -- a single-DSN
            #   install fails until the roles are split, so the step cannot be forgotten silently
            #   (12.e) -- and beside it whether the database lets the worker's OS user in with no
            #   password at all, which keeping VIBEY_PG_URL out of model processes cannot cover.
            #   TODO: `db-passwordless` overlaps ADR-0055's `local-auth`; both now FAIL
            #   (sub-doctrine 10.j, ADR-0061); reviewers to decide whether to consolidate.
            # - a hub listening where vibey.toml does not declare it may (ADR-0067), a FAIL;
            # - what Ollama holds, only when a local engine runs: a model held far above the context
            #   vibey asks for is reloaded by the first request -- a WARN, never a failure;
            # - sub-doctrine 8.i's window, zone and location source (10.f); an unplaced host FAILs;
            # - gates waiting on a person nobody will tell: reported, never failed;
            # - #1189, whether the worker and the delivery bridge are kept running, and the newest
            #   host-health record: missing is a WARN, a FAIL when `required = true` (12.e);
            # - LLM tooling: per detected client, each surface vibey offers it (ACP agent, MCP
            #   server, the vibey-chat-driver skill, the plugin), present, missing (a WARN, with the
            #   command that fixes it) or not applicable. It only reads, and never fails doctor.
            # - run inputs (ADR-0105): which store `[inputs]` puts in force, the config file it came
            #   from, and whether it answers (one ListObjectsV2 for a SeaweedFS store; credentials
            #   named by variable, never shown). A worker whose store resolves elsewhere (N7) shows.
            # - web search, before LLM tooling: whether the local SearXNG answers (a WARN when it
            #   does not) and whether a Brave backup is configured, by variable, never the key.
            # - the loop bus (#892), first: only when the queue or the engines use it, the
            #   broker, each loop's router and each model's seat; a fault there fails doctor.
            # Each is built from the name it stands under here when doctor runs.
            composed = CliComposition.current()
            database = composed.database_doctor
            checks = DoctorChecks(
                DoctorProbes.local_doctor().for_doctor(
                    database_security=Main._database_security_section
                    if database is None
                    else database.security,
                    passwordless_reach=Main._passwordless_reach_section
                    if database is None
                    else database.passwordless,
                    hub_exposure=Serve.serve_instance().exposure_line,
                    sabbath=Sabbath.sabbath().doctor_lines,
                    gate_notices=GateNoticesSupport.gate_notice_doctor().line,
                    supervisor=(composed.supervisor or SupervisorCommand.supervisor()).doctor_lines,
                    host_health=(
                        composed.host_health or HostHealthDoctor.host_health()
                    ).doctor_lines,
                    ollama_residency=composed.ollama_residency,
                    ollama_enabled=lambda: local.any_enabled,
                    llm_tooling=(
                        composed.llm_tooling or LlmToolingSection.llm_tooling_section()
                    ).doctor_lines,
                    web_search=(
                        composed.web_search or WebSearchDoctor.web_search_doctor()
                    ).doctor_lines,
                    isolation=IsolationDoctor.isolation_doctor().doctor_lines,
                    run_inputs=RunInputsDoctor.run_inputs_doctor().doctor_lines,
                    loop_bus=(composed.loop_bus or LoopBusDoctor.loop_bus_doctor()).doctor_lines,
                    eternity=EternityCommand().doctor_section(),
                )
            )
            found: list[DoctorResult] = []
            async for section, results in checks.each():
                section.show(out, results)
                found.extend(results)
            failed = (conformance and not all_ok) or not checks.passed(found)
            out.finish(not failed)
            if failed:
                raise typer.Exit(1)

        async def run_cluster_doctor() -> None:
            from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
            from vibey.infrastructure.engine.services.cluster_preflight import ClusterPreflight
            from vibey.infrastructure.engine.services.engine_auth_check import EngineAuthCheck
            from vibey.infrastructure.engine.services.interfaces.cluster_preflight_interface import (
                ClusterPreflightInterface,
            )

            # The engine check needs what the worker was TOLD to run, not what is on
            # PATH: every runner ships in the image (ADR-0037), so presence says nothing.
            try:
                engine_auth = EngineAuthCheck.for_worker(
                    engines=worker_engines,
                    provider=worker_provider,
                    which=CliComposition.current().locator.which,
                )
            except ValueError as exc:
                out.error(f"Invalid worker flag: {exc}")
                raise typer.Exit(Errors.EXIT_USAGE) from exc
            sweep = CliComposition.current().cluster_preflight or ClusterPreflight
            preflight: ClusterPreflightInterface = sweep(
                engine_auth=engine_auth,
                database_security=CliComposition.current().database_security,
            )
            checks = await preflight.run(
                dsn=BootstrapSupport.database_url(),
                workspace=Path.cwd(),
                migrations_dir=BootstrapSupport.migrations_dir(),
                environ=os.environ,
                uid=os.getuid(),
            )
            for check in checks:
                out.cluster_check(check.mark, check.name, check.detail)
            passed = ClusterPreflight.all_ok(checks)
            out.finish(passed)
            if not passed:
                raise typer.Exit(1)

        if cluster:
            asyncio.run(run_cluster_doctor())
            return
        if worker_engines is not None or worker_provider is not None:
            out.error(
                "--engines and --provider describe the worker; they apply only with --cluster"
            )
            raise typer.Exit(Errors.EXIT_USAGE)

        asyncio.run(run_doctor())

    _database_security_section = DoctorProbes.local_database_doctor().security

    """`vibey doctor`'s database section (ADR-0055), now in `cli/doctor_probes.py`. Kept under this
name, which `doctor` reads each time it runs, so what stands here is what doctor runs."""

    @staticmethod
    @app.command("migrate")
    def migrate() -> None:
        """Apply migrations as the owner and reconcile the application role's grants.

        Reads the owner's DSN from VIBEY_PG_MIGRATE_URL and the application's from
        VIBEY_PG_URL (ADR-0055). Creates the application role if it is missing and its
        DSN carries a password, revokes every privilege it holds, grants exactly the
        declared ones, then connects as it and reports whether the ledger guard is in
        force. Exits 1 when it is not, so an install still running as one role cannot
        pass this step silently. Exits 1 too when the install carries no migrations at
        all: `applied 0 migration(s)` over an empty set would be success nobody observed.
        """
        from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
        from vibey.infrastructure.engine.repositories.database_role_reconciler import (
            DatabaseRoleReconciler,
        )
        from vibey.infrastructure.engine.repositories.ledger_guard_inspector import (
            LedgerGuardInspector,
        )
        from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
        from vibey.infrastructure.engine.repositories.owner_migration import OwnerMigration
        from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator
        from vibey.infrastructure.engine.services.interfaces.migration_catalog_interface import (
            MigrationCatalogInterface,
        )

        owner_url = os.environ.get(DatabaseEndpoints.MIGRATE_ENV, "").strip()
        if not owner_url:
            typer.echo(
                f"{DatabaseEndpoints.MIGRATE_ENV} is not set: `vibey migrate` runs as the "
                "schema's owner, and needs that role's DSN"
            )
            raise typer.Exit(Errors.EXIT_USAGE)
        app_url = os.environ.get(DatabaseEndpoints.APP_ENV, "").strip()
        runner = OwnerMigration(
            migrator=PostgresMigrator.from_environ(os.environ),
            reconciler=DatabaseRoleReconciler(),
            inspector=LedgerGuardInspector(),
        )
        catalog: MigrationCatalogInterface = MigrationCatalog.packaged()
        try:
            # Read before connecting: an install with no migrations is refused whatever
            # state the database is in, and names the directory it looked in.
            migrations = catalog.migrations()
            report = asyncio.run(
                runner.run(
                    owner_url=owner_url,
                    app=DatabaseEndpoints(app_url=app_url) if app_url else None,
                    migrations=migrations,
                )
            )
        except VibeyError as exc:
            # A refusal (no migrations shipped, a missing role the owner may not create, an
            # application role that cannot be guarded) is the answer, said plainly -- not a
            # traceback.
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from None
        typer.echo(
            f"applied {len(report.applied)} migration(s)"
            + (f": {', '.join(report.applied)}" if report.applied else "")
        )
        if report.reconciled_role is not None:
            typer.echo(f"granted {report.reconciled_role} exactly the declared privileges")
        if report.guard is None:
            typer.echo(
                f"{DatabaseEndpoints.APP_ENV} is not set: no application role reconciled, and "
                "the ledger guard was not checked"
            )
            raise typer.Exit(1)
        typer.echo(f"ledger guard {report.guard.describe()}")
        if not report.guard.in_force:
            raise typer.Exit(1)

    @staticmethod
    @app.command("operator")
    def operator(
        namespace: Annotated[
            str | None,
            typer.Option(
                "--namespace",
                help="Watch a single namespace (default: cluster-wide)",
            ),
        ] = None,
    ) -> None:
        """Run the Kubernetes operator: reconcile VibeyProject custom resources."""
        # Imported here, not at module scope: kopf and the Kubernetes client are
        # an optional extra, and `vibey worker` on a laptop should not require
        # them to start.
        try:
            run_operator = CliComposition.current().operator_runner
        except ImportError as exc:
            typer.echo("operator support is not installed: pip install 'vibey-engine[operator]'")
            raise typer.Exit(1) from exc

        run_operator(namespace=namespace)

    @staticmethod
    async def _sweep_loop_snapshots(
        logger: LoggerInterface,
        projects: ProjectReaderInterface,
        *,
        compose: Callable[..., LoopCapabilitiesServiceInterface] | None = None,
        deadline_of: Callable[..., timedelta] | None = None,
    ) -> None:
        """Removes the run snapshots a crashed worker left, once, before this worker claims a job
        (SP-LOOPS Phase 4, R10): those older than the person's `[loops] snapshot_max_age_days` or
        the longest engine run deadline any registered project can use and an hour, whichever is
        longer, so no running session loses its snapshot. The snapshot folder is the person's and
        every project's runs share it, so every project counts, not only the ones this worker
        serves. Projects that cannot be listed mean no sweep: a shorter age could remove a live
        run's folder. A sweep that cannot run is logged and never stops the worker: a run's own
        folder is still removed when its run ends.

        Module-level, as the `worker` command it serves is a module-level typer function; naming
        the step keeps its refusal arms reachable from a test without a database (ADR-0016's last
        resort, stated). The composition is looked up at call time, as `build_full_worker` is."""
        from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport

        try:
            known = await projects.list_all()
        except Exception as exc:  # the database's own errors, whatever they are: never sweep short
            logger.warning("loop_snapshot_sweep_refused", error=str(exc))
            return
        try:
            # Inside the guard: a deadline arithmetic cannot carry is a refused sweep, never a
            # worker that cannot start.
            longest = deadline_of or BootstrapSupport.longest_engine_run_deadline
            deadline = longest(record.config for record in known)
            service = compose or BootstrapSupport.loop_capabilities_service
            report = service(deadline).sweep()
        except (ArithmeticError, ConfigError, OSError, ValueError) as exc:
            logger.warning("loop_snapshot_sweep_refused", error=str(exc))
            return
        logger.info("loop_snapshot_sweep", removed=len(report.removed), refused=len(report.refused))
        for path, reason in report.refused:
            logger.warning("loop_snapshot_left", path=str(path), reason=reason)

    @staticmethod
    def _sweep_session_registry(
        logger: LoggerInterface,
        *,
        compose: Callable[..., SessionRegistrySweepInterface] | None = None,
    ) -> None:
        """Removes the session principals a crashed or killed worker never revoked, once, before
        this worker claims a job (SP-LOOPS Phase 6, Task 7; R4): the registry entries in the hub's
        state folder whose expiry -- the run deadline and an hour after the mint -- has passed. The
        hub refuses them already, so this is disk hygiene; their token files go with their run
        folders under `_sweep_loop_snapshots`. A live entry is never removed, an unreadable one is
        named and kept, and a sweep that cannot run is logged and never stops the worker.

        Module-level, as `_sweep_loop_snapshots` is and for the same reason (ADR-0016's last
        resort, stated)."""
        from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport

        try:
            report = (compose or BootstrapSupport.session_registry_sweep)().sweep()
        except (ConfigError, OSError, ValueError) as exc:
            logger.warning("session_registry_sweep_refused", error=str(exc))
            return
        logger.info(
            "session_registry_sweep",
            removed=len(report.removed),
            kept=report.kept,
            refused=len(report.refused),
        )
        for reason in report.refused:
            logger.warning("session_registry_entry_left", reason=reason)

    @staticmethod
    def _lanes(asked: int, *, engines: int | None, declared: int | None) -> int:
        """The lanes to run for `--parallelism`, said when fewer than asked."""
        count, why = EnginePlan.build_parallelism(
            asked=asked,
            engines=engines,
            config_parallelism=declared,
            cpu_count=CliComposition.current().cpu_count() or 1,
        )
        if why:
            typer.echo(f"asked for {asked}, running {count}: {why}")
        return count

    @staticmethod
    @app.command("worker")
    def worker(
        engines_opt: Annotated[
            str | None,
            typer.Option("--engines", help="Comma-separated list of engines to use"),
        ] = None,
        parallelism: Annotated[
            int,
            typer.Option(
                "--parallelism",
                "-j",
                min=1,
                max=16,
                help=(
                    "Lanes to run. One project gets at most two per engine unless "
                    "\\[phases.build] parallelism in vibey.toml says otherwise, and never "
                    "more than the CPUs."
                ),
            ),
        ] = 1,
        once: Annotated[
            bool,
            typer.Option("--once", help="Process one job and exit"),
        ] = False,
        provider_opt: Annotated[
            str | None, typer.Option("--provider", help=Main._PROVIDER_HELP)
        ] = None,
        max_turns: Annotated[int, typer.Option("--max-turns", min=1)] = 25,
        max_dollars: Annotated[float, typer.Option("--max-dollars", min=0.01, max=10)] = 2.0,
        ollama_model: Annotated[
            str | None,
            typer.Option("--ollama-model", help=Main._OLLAMA_MODEL_HELP),
        ] = None,
        project_opt: Annotated[
            UUID | None,
            typer.Option("--project", help="Project id (default: the latest project)"),
        ] = None,
        wait_for_project: Annotated[
            float | None,
            typer.Option(
                "--wait-for-project",
                min=1.0,
                help=(
                    "Poll every N seconds for a project instead of exiting when none "
                    "exists. For long-lived deployments, where exiting means a "
                    "restart loop until someone creates one."
                ),
            ),
        ] = None,
        cloud: Annotated[
            str | None,
            typer.Option(
                "--cloud",
                help="Cloud client for the deploy stage set: 'memory' (default; touches no "
                "real infrastructure) or 'cli' (the [deploy].target provider's own CLI, "
                "`openstack` or `az`, which mutates real resources on consented deploys)",
            ),
        ] = None,
        azure: Annotated[
            str | None,
            typer.Option(
                "--azure",
                hidden=True,
                help="Deprecated alias of --cloud: 'az' is --cloud cli for a project whose "
                "[deploy].target is 'azure'",
            ),
        ] = None,
        all_projects: Annotated[
            bool,
            typer.Option(
                "--all-projects",
                help=(
                    "Serve every project: claim the next ready job in any project, in the "
                    "claim's own order, through that project's own loop (#1189). Waits for "
                    "work instead of exiting when there is none. Not with --project or "
                    "--wait-for-project."
                ),
            ),
        ] = False,
        ignore_sabbath: Main.IgnoreSabbath = False,
        eternity_mode: Annotated[
            bool,
            typer.Option(
                "--eternity",
                help=(
                    "Run for ever without wearing this host out: one lane at a time, rest "
                    "after each job (an 80% duty cycle by default), and back off when the "
                    "host is strained. Limits come from `[eternity]` in ./vibey.toml."
                ),
            ),
        ] = False,
        auto_answer: Annotated[
            bool,
            typer.Option(
                "--auto-answer",
                help=(
                    "Answer this project's waiting gates for you, so the run keeps going: the "
                    "DESIGN interview's questions with their own defaults, and a grant of more "
                    "attempts or repair rounds when a job runs out, or a delivery its worker "
                    "dropped. Never a spending gate, an approval or a review. For this one "
                    "worker only, one project only (not with --all-projects), up to "
                    "--auto-answer-limit answers; each is recorded on the ledger as "
                    "'auto-answer'."
                ),
            ),
        ] = False,
        auto_answer_limit: Annotated[
            int,
            typer.Option(
                "--auto-answer-limit",
                min=1,
                help="The most answers --auto-answer gives before every gate waits for a person.",
            ),
        ] = GateAutoAnswerPolicy.DEFAULT_AUTO_ANSWER_LIMIT,
        local_max_turns: Annotated[
            str | None,
            typer.Option(
                "--local-max-turns",
                help=(
                    "The turn limit each local runner (gptossloop, qwenloop) session is started "
                    "with, in place of its per-effort 8, 16, 40, 64 or 96: a whole number, or "
                    "'unlimited' (a count no session reaches). A turn limit is a cost control and "
                    "a local model costs nothing per turn. A session still ends when it reports "
                    "the task done, is stopped, or fails. Same as VIBEY_LOCAL_MAX_TURNS."
                ),
            ),
        ] = None,
        auto_record_research_gaps: Annotated[
            bool,
            typer.Option(
                "--auto-record-research-gaps",
                help=(
                    "DESIGN research that can obtain no evidence (no search backend, no "
                    "VIBEY_EVIDENCE_DIR) records the topic as not researched and goes on, instead of "
                    "parking a research_evidence gate; a gate already parked is answered so it runs "
                    "again. The spec then says what was not researched. Sets "
                    "VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE=record_gap for this worker. One project."
                ),
            ),
        ] = False,
        autonomous: Annotated[
            bool,
            typer.Option(
                "--autonomous",
                help=(
                    "Every switch that is safe to leave on for an unattended run: --auto-answer, "
                    "--auto-accept-all and --auto-record-research-gaps. Never --auto-publish (it "
                    "sends the work to GitHub, so it is its own flag), never a deployment, and never "
                    "a spending gate. One worker, one project."
                ),
            ),
        ] = False,
        auto_accept_design: Annotated[
            bool,
            typer.Option(
                "--auto-accept-design",
                help=(
                    "Accept this project's DESIGN spec yourself once DESIGN has finished, instead "
                    "of waiting for `vibey design accept`: your decision that the spec is right, "
                    "given in advance. For this one worker and one project (not with "
                    "--all-projects). It never opts into VISUAL_DESIGN, and the acceptance guards "
                    "still apply. The ledger names who accepted ('auto-accept-design')."
                ),
            ),
        ] = False,
        auto_accept_review: Annotated[
            bool,
            typer.Option(
                "--auto-accept-review",
                help=(
                    "Accept this project's REVIEW approval gate yourself (the verdict 'accept', "
                    "never 'changes' or 'cancel'). Your decision that the review is good, given in "
                    "advance, for this one worker and one project. Recorded on the ledger as "
                    "'auto-answer'."
                ),
            ),
        ] = False,
        auto_finish_local: Annotated[
            bool,
            typer.Option(
                "--auto-finish-local",
                help=(
                    "Answer the deployment choice after REVIEW with 'local_only', so the project "
                    "finishes without deploying. It never answers 'deploy': a deployment is a "
                    "separate decision, and consent to change real infrastructure has no flag."
                ),
            ),
        ] = False,
        auto_publish: Annotated[
            bool,
            typer.Option(
                "--auto-publish",
                help=(
                    "Answer this project's publish interview with 'accept_defaults': publish exactly "
                    "what its prompt shows, a draft pull request (or a new private repository for a "
                    "project with no remote), never 'custom'. This sends the finished work to "
                    "GitHub, so it is its own flag: no other --auto-accept flag implies it. Only "
                    "for a project whose `[publish] mode` is `interview`; one worker, one project."
                ),
            ),
        ] = False,
        auto_accept_all: Annotated[
            bool,
            typer.Option(
                "--auto-accept-all",
                help=(
                    "--auto-accept-design, --auto-accept-review and --auto-finish-local together: "
                    "every acceptance from DESIGN through REVIEW, finishing local. Not "
                    "--auto-answer (the retry and interview gates stay yours unless you add it), "
                    "and never a deployment or a spending gate."
                ),
            ),
        ] = False,
        accept_spec_json: Annotated[
            Path | None,
            typer.Option(
                "--accept-spec-json",
                help=(
                    "With --auto-accept-design: import this reviewed spec JSON (the same file "
                    "`vibey design accept --spec-json` takes) just before accepting, instead of "
                    "accepting what the synthesizer wrote. It waits for DESIGN to finish first; to "
                    "skip DESIGN altogether, give the spec to `vibey new --accept-spec-json`."
                ),
            ),
        ] = None,
    ) -> None:
        """Long-running worker: LISTEN vibey_job_ready, dispatch across all phases."""

        from vibey.application.engine.services.multi_project_worker import MultiProjectWorker
        from vibey.application.engine.services.worker_loop import WorkerLoop
        from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
        from vibey.domain.engine.models.engine_id import EngineId
        from vibey.domain.engine.services.engine import Engine
        from vibey.infrastructure.engine.services.local_endpoint_environment import (
            LocalEndpointEnvironment,
        )
        from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
            ScriptedWorkPlanProducer,
        )

        allow_list: frozenset[EngineId] | None = None
        if engines_opt:
            try:
                allow_list = frozenset(
                    EngineId(name)
                    for name in Engine.expand_loop_keywords(
                        e.strip() for e in engines_opt.split(",")
                    )
                )
            except ValueError as exc:
                typer.echo(f"Invalid engine: {exc}")
                raise typer.Exit(2) from exc
        if provider_opt is not None and Main._PROVIDER_ALIASES.get(
            provider_opt, provider_opt
        ) not in (Main._PROVIDERS):
            typer.echo(Main._UNKNOWN_PROVIDER)
            raise typer.Exit(2)
        if azure is not None and azure not in ("memory", "az"):
            typer.echo("--azure must be 'memory' or 'az'")
            raise typer.Exit(2)
        if cloud is not None and azure is not None:
            typer.echo("--azure is a deprecated alias of --cloud; pass only --cloud")
            raise typer.Exit(2)
        if cloud is not None and cloud not in ("memory", "cli"):
            typer.echo("--cloud must be 'memory' or 'cli'")
            raise typer.Exit(2)
        cloud_mode = cloud if cloud is not None else ("cli" if azure == "az" else "memory")
        if all_projects and (project_opt is not None or wait_for_project is not None):
            typer.echo("--all-projects serves every project: drop --project and --wait-for-project")
            raise typer.Exit(Errors.EXIT_USAGE)
        # `--autonomous` is the switches that are safe to leave on, together; each is still its own.
        auto_answer_on = auto_answer or autonomous
        record_gaps_on = auto_record_research_gaps or autonomous
        if auto_answer_on and all_projects:
            typer.echo(
                "--auto-answer and --autonomous answer one project's gates: use --project, not "
                "--all-projects"
            )
            raise typer.Exit(Errors.EXIT_USAGE)
        if local_max_turns is not None:
            try:
                LocalEngines.apply_local_max_turns(local_max_turns, os.environ)
            except ConfigError as exc:
                typer.echo(f"--local-max-turns: {exc.message}", err=True)
                raise typer.Exit(Errors.EXIT_USAGE) from exc
            typer.echo(f"local engines: turn limit {local_max_turns.strip()} per session", err=True)
        if record_gaps_on:
            os.environ[ConfigLoader.DESIGN_RESEARCH_ON_UNAVAILABLE_ENV] = "record_gap"
            typer.echo(
                "DESIGN research: a topic with no evidence is recorded as not researched, never a gate",
                err=True,
            )
        # `--auto-accept-all` is the three acceptances together, and nothing else.
        accept_design_on = auto_accept_design or auto_accept_all or autonomous
        accept_review_on = auto_accept_review or auto_accept_all or autonomous
        finish_local_on = auto_finish_local or auto_accept_all or autonomous
        if (
            accept_design_on
            or accept_review_on
            or finish_local_on
            or auto_publish
            or record_gaps_on
        ) and all_projects:
            typer.echo(
                "--auto-accept-design, --auto-accept-review, --auto-finish-local, --auto-publish, "
                "--auto-record-research-gaps, --auto-accept-all and --autonomous act on one "
                "project's decisions: use --project, not --all-projects"
            )
            raise typer.Exit(Errors.EXIT_USAGE)
        if accept_spec_json is not None and not accept_design_on:
            typer.echo(
                "--accept-spec-json belongs to --auto-accept-design: add that flag, or drop it"
            )
            raise typer.Exit(Errors.EXIT_USAGE)
        accept_spec: DesignSpec | None = None
        if accept_spec_json is not None:
            try:
                accept_spec = Main._load_spec(accept_spec_json)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                typer.echo(
                    f"--accept-spec-json {accept_spec_json}: cannot be read as a spec ({exc!r})"
                )
                raise typer.Exit(Errors.EXIT_USAGE) from exc

        async def run_worker() -> None:
            # Shared by every drive loop, so jobs blocked by one cause raise one gate.
            gate_lock = asyncio.Lock()
            from vibey.application.engine.services.interfaces.work_plan_producer_interface import (
                WorkPlanProducerInterface,
            )
            from vibey.infrastructure.engine.services.claude_loop_work_plan_producer import (
                ClaudeLoopWorkPlanProducer,
            )

            # Kubernetes scale-in is SIGTERM, a wait, then SIGKILL. A
            # worker that ignores SIGTERM keeps claiming jobs it cannot
            # possibly finish: the kill lands mid-session, the lease is
            # orphaned, and a paid turn is thrown away. Draining means
            # exactly one thing -- finish the job in hand, claim no more --
            # so the flag is read between jobs and nowhere else. Checking
            # it mid-job would be the very truncation it exists to avoid.
            #
            # SIGTERM only, deliberately. Ctrl-C keeps its immediate-abort
            # semantics: an operator who interrupts a foreground worker
            # means now, not "in up to two hours".
            #
            # Registered as the very first thing once the event loop is
            # running -- before any I/O (DB connect, project lookup). On a
            # freshly scaled pod, kubelet's SIGTERM can arrive within
            # milliseconds of the process starting, and PID 1 silently
            # drops an unhandled signal rather than queuing it: a handler
            # installed even one await later can lose the race and never
            # see the signal that was actually sent.
            draining = asyncio.Event()

            def _begin_drain() -> None:
                typer.echo("draining on SIGTERM: finishing in-flight job, claiming no more")
                draining.set()

            asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, _begin_drain)

            # The handler above is installed as early as the event loop allows, and that is
            # still not early enough: everything before it -- interpreter start, imports,
            # argument parsing -- is time in which SIGTERM sent to PID 1 is DISCARDED rather
            # than queued, because its disposition was still SIG_DFL. A scale-in that lands in
            # that window is not delivered late; it is never delivered, and the pod then runs
            # until terminationGracePeriodSeconds expires. For a worker that is two hours.
            #
            # So ask the latch, armed at import time, whether it already happened. Observed on
            # minikube: a pod deleted 0.2s after its container started, which then sat through
            # the full grace period claiming jobs nobody was waiting for.
            latch = CliComposition.current().sigterm
            latch.release()
            if latch.fired:
                typer.echo("SIGTERM arrived during startup; draining immediately", err=True)
                draining.set()

            typer.echo("sigterm handler registered", err=True)

            async with CliComposition.current().open_app() as resources:
                # ADR-0055: a worker whose role could rewrite the ledger says so at every
                # start, on stderr, and names the fix; it still runs, so an upgrade never
                # strands an install, and `vibey doctor` fails until the roles are split.
                guard = resources.ledger_guard
                if guard is not None and not guard.in_force:
                    typer.echo(
                        f"error: ledger guard {guard.describe()} -- split the roles: "
                        "docs/reference/configuration.md#database-roles",
                        err=True,
                    )

                # SP-LOOPS Phase 4, R10: once, before any job is claimed, and here rather than
                # before the event loop, as every registered project's run deadline is now readable.
                await Main._sweep_loop_snapshots(
                    StructlogAppLogger(owner="worker"), resources.projects
                )
                # SP-LOOPS Phase 6, Task 7: the session principals those crashed runs never revoked.
                Main._sweep_session_registry(StructlogAppLogger(owner="worker"))

                # Sovereign by default (8.b, #322); an explicit --provider still wins.
                provider = Main._resolve_provider(provider_opt)
                # 8.i: one gate for every loop. The worker keeps running through the window,
                # claiming nothing, and claims again on the first poll after it.
                if ignore_sabbath:
                    Main._sabbath().decline_if_resting("worker", ignore=True)
                sabbath = Main._sabbath().gate(ignore=ignore_sabbath)
                # #1178: one gate for every loop, so the host has one lane and one rest.
                try:
                    eternity = EternityCommand().gate(force=eternity_mode)
                except ValueError as exc:
                    typer.echo(f"error: {exc}", err=True)
                    raise typer.Exit(Errors.EXIT_USAGE) from exc
                if eternity is not None:
                    typer.echo("eternity: one lane at a time; see `vibey eternity`", err=True)
                try:
                    web_settings = WebSearchSettings.from_environment(os.environ)
                except ConfigError as exc:
                    typer.echo(f"error: {exc}", err=True)
                    raise typer.Exit(Errors.EXIT_USAGE) from exc
                # A session searches only through the hub, with its own grant, minted for each BUILD
                # run (SP-LOOPS Phase 6): it is never told a search backend's address or a key. Its
                # plan names this worker's own `vibey`, absolute, as the command to search with.
                running_vibey = Web.vibey_command(sys.argv[0])
                typer.echo(Web.web_search_line(web_settings), err=True)
                auto_answers: GateAutoAnswerSweepInterface | None = None
                if (
                    auto_answer_on
                    or accept_review_on
                    or finish_local_on
                    or auto_publish
                    or record_gaps_on
                ):
                    policy = GateAutoAnswerPolicy(
                        limit=auto_answer_limit,
                        answer_retries=auto_answer_on,
                        accept_review=accept_review_on,
                        finish_local=finish_local_on,
                        publish=auto_publish,
                        record_research_gaps=record_gaps_on,
                    )
                    build_answers = (
                        CliComposition.current().gate_auto_answer_sweep or GateAutoAnswerSweep
                    )
                    auto_answers = build_answers(
                        gates=resources.gates,
                        answers=resources.gate_answers,
                        policy=policy,
                        clock=resources.clock,
                        logger=StructlogAppLogger(owner="auto-answer"),
                    )
                    typer.echo(GateAutoAnswer.auto_answer_startup_line(policy), err=True)

                design_accept: DesignAutoAcceptInterface | None = None
                if accept_design_on:
                    build_accept = CliComposition.current().design_auto_accept or DesignAutoAccept
                    design_accept = build_accept(
                        projects=resources.projects,
                        jobs=resources.jobs,
                        specs=resources.design_specs,
                        acceptor=DesignAcceptanceService(
                            projects=resources.projects,
                            ledger=resources.design_ledger,
                            specs=resources.design_specs,
                            jobs=resources.jobs,
                            clock=SystemClock(),
                        ),
                        logger=StructlogAppLogger(owner="auto-accept-design"),
                        spec=accept_spec,
                    )
                    typer.echo(
                        DesignAutoAcceptSupport.auto_accept_design_startup_line(
                            str(accept_spec_json) if accept_spec_json is not None else None
                        ),
                        err=True,
                    )

                # Set by the first project served that switches a local engine on: only then is
                # the local runtime asked what is resident, so a paid-only machine never fails.
                local_engines_on = asyncio.Event()

                async def loops_for(project: ProjectRecord, slots: int | None) -> list[WorkerLoop]:
                    """One project's loops, built exactly as a single-project worker builds
                    them. A refusal is said and raised as typer.Exit: the single-project
                    worker exits with it; `--all-projects` leaves that project's jobs queued."""
                    if not isinstance(project.phase, Phase):
                        typer.echo(
                            f"project {project.project_id} has unknown phase "
                            f"{project.phase.value!r}; refusing to dispatch; upgrade vibey",
                            err=True,
                        )
                        raise typer.Exit(1)

                    # Which cloud is the project's reviewed declaration (ADR-0042), never a
                    # flag, so it is settled per project before anything is built for it.
                    deploy = Main._declared_deploy(project)
                    cloud_client: CloudClientPortInterface | None = None
                    if cloud_mode == "cli":
                        if azure == "az" and deploy.target != "azure":
                            typer.echo(
                                '--azure az requires [deploy].target = "azure"; this project\'s '
                                f"target is {deploy.target!r} -- use --cloud cli"
                            )
                            raise typer.Exit(Errors.EXIT_USAGE)
                        cloud_clients = CliComposition.current().cloud_clients
                        cloud_client = await cloud_clients.select(deploy.target)
                        if cloud_client is None:
                            typer.echo(
                                f"--cloud cli with [deploy].target = {deploy.target!r} requires "
                                f"{cloud_clients.login_hint(deploy.target)}"
                            )
                            raise typer.Exit(1)

                    design_provider: DesignProviderInterface
                    decomposer: WorkPlanProducerInterface
                    declared_runner = DeclaredRunner.from_config(project.config)
                    # The gptossloop branch fills this with its one client, and VISUAL_DESIGN
                    # reuses it; under any other provider VISUAL_DESIGN builds its own.
                    chat: OllamaChatClientInterface | None = None
                    if provider == "claudeloop":
                        claude_process, session_isolation = Main._claude_session(
                            resources,
                            project,
                            owner=f"worker-{os.getpid()}",
                            max_turns=max_turns,
                            max_dollars=max_dollars,
                            spend_recorder=Main._build_spend_recorder(
                                resources.ledger,
                                project.project_id,
                                project.cycle,
                                project.phase,
                                engine_id=EngineId.CLAUDELOOP,
                            ),
                        )
                        design_provider = ClaudeLoopDesignProvider(
                            process=claude_process,
                            worktree_path=project.repo_path,
                            isolation=session_isolation,
                        )
                        decomposer = ClaudeLoopWorkPlanProducer(
                            declared=declared_runner,
                            process=claude_process,
                            worktree_path=project.repo_path,
                            isolation=session_isolation,
                        )
                    elif provider == "gptossloop":
                        # Doctrine 8.a: the sovereign path is the preferred way to run, so the
                        # long-running worker has to be able to select it too, not just the
                        # one-shot `vibey work` -- and for DECOMPOSE as well as DESIGN. This
                        # used to hand BUILD's plan to ScriptedWorkPlanProducer, the test fake,
                        # whose items carry no verification commands. One client, so both
                        # providers talk to the same server and model.
                        from vibey.infrastructure.engine.services.gptossloop_work_plan_producer import (
                            GptossloopWorkPlanProducer,
                        )

                        chat = OllamaChatClient.from_environment(
                            os.environ,
                            model=ollama_model,
                            transport=Main._ollama_transport(resources),
                            turns=Main._sovereign_turns(
                                ledger=resources.ledger,
                                projects=resources.projects,
                                project_id=project.project_id,
                            ),
                        )
                        design_provider = GptossloopDesignProvider.from_environment(
                            os.environ, chat=chat
                        )
                        decomposer = GptossloopWorkPlanProducer(chat=chat, declared=declared_runner)
                    else:
                        design_provider = ScriptedDesignProvider()
                        decomposer = ScriptedWorkPlanProducer()

                    # The pool has to be the one `build_full_worker` will actually run, so ask
                    # the same resolver it does instead of keeping a second copy of the rule.
                    # Without this a local engine was the one engine the startup sweep could
                    # not see: it ran, but its conformance warning never appeared, so an
                    # operator depending on it had no way to learn it would never be selected.
                    # `--ollama-model` reaches gptossloop's process as GPTOSSLOOP_MODEL too, so
                    # the BUILD engine and the DESIGN/DECOMPOSE providers run the same model.
                    local = LocalEngineSettings(environ=os.environ, config=project.config)
                    if local.enabled_engines:
                        local_engines_on.set()
                    for notice in local.notices:
                        typer.echo(f"note: {notice}")
                    adapters = dict(resources.engine_adapters)
                    endpoint = LocalEndpointEnvironment(os.environ, model=ollama_model)
                    for engine_id, local_adapter in local.adapters(endpoint).items():
                        adapters.setdefault(engine_id, local_adapter)
                    # The sweep probes each engine's auth, so it must probe with what the
                    # engine's sessions will actually receive: the project's
                    # `engine_environment` on top of the defaults. Without it a credential the
                    # project declares (a vendor's service-account file, say) was invisible to the
                    # auth check, and the engine read "auth FAIL" although its sessions would
                    # authenticate.
                    engine_environment = EngineEnvironmentPolicy.from_config(
                        project.config
                    ).with_vibey_command(running_vibey)
                    adapters = {
                        engine_id: Main._composed_engine(engine_environment.applied_to(adapter))
                        for engine_id, adapter in adapters.items()
                    }
                    if allow_list is not None:
                        allowed = {eid: a for eid, a in adapters.items() if eid in allow_list}
                        # An allow-list matching nothing used to start a worker with zero
                        # engines, which then deferred every engine-driven job every five
                        # minutes, forever, saying nothing. Nothing downstream can recover from
                        # that, so the only honest answer is to refuse at startup and say why.
                        if not allowed:
                            available = ", ".join(sorted(e.value for e in adapters))
                            typer.echo(
                                f"--engines {engines_opt} matches none of this worker's engines "
                                f"({available}); a sovereign engine joins them only with its "
                                "switch on -- gptossloop with VIBEY_FEATURE_GPTOSSLOOP=1, "
                                "qwenloop with VIBEY_FEATURE_QWENLOOP=1, or the same keys under "
                                "[features] in the project's config when that environment "
                                "override is unset. claudeloop-local joins only when the project "
                                "declares it in [engines].enabled or in its VibeyProject engines "
                                "list."
                            )
                            raise typer.Exit(Errors.EXIT_USAGE)
                        adapters = allowed

                    # In service mode the sweep probes through the bus, as the jobs will run.
                    adapters = BootstrapSupport.worker_engine_adapters(
                        resources,
                        adapters,
                        owner=f"worker-{os.getpid()}",
                        project_config=project.config,
                    )

                    preflight_report = await resources.conductor_preflight.run(
                        project_id=project.project_id,
                        adapters=adapters,
                    )
                    # A local engine's health is re-read at every selection, so the
                    # warning would not be true of it.
                    ineligible = [
                        e
                        for e in preflight_report.ineligible_engines
                        if e not in local.enabled_engines
                    ]
                    if ineligible:
                        names = ", ".join(sorted(e.value for e in ineligible))
                        typer.echo(
                            f"warning: no recorded conformance for {names} -- engine-driven "
                            "jobs will not select them until `vibey doctor --conformance "
                            "--record` passes"
                        )

                    feasibility = preflight_report.feasibility
                    location = (
                        ""
                        if feasibility.blocked_at is None
                        else f" — blocked at stage {feasibility.blocked_at!r}"
                    )
                    basis = (
                        f"; first repair: {feasibility.first_repair}"
                        if feasibility.first_repair is not None
                        else (
                            f"; {feasibility.required_measured} of {feasibility.required} "
                            "required coordinates measured; no measured shortfall"
                        )
                    )
                    typer.echo(
                        f"preflight feasibility: {feasibility.status.upper()}{location}{basis}",
                        err=feasibility.status == "infeasible",
                    )

                    if eternity is not None:
                        count = 1
                    elif slots is not None:
                        count = slots
                    else:
                        count = Main._lanes(
                            parallelism,
                            engines=len(adapters),
                            declared=EnginePlan.declared_parallelism(project.config),
                        )
                    return [
                        BootstrapSupport.build_full_worker(
                            gate_lock=gate_lock,
                            resources=resources,
                            project=project,
                            design_provider=design_provider,
                            visual_provider=Main._visual_provider(
                                provider,
                                ollama_model=ollama_model,
                                chat=chat,
                                transport=Main._ollama_transport(resources),
                                turns=Main._sovereign_turns(
                                    ledger=resources.ledger,
                                    projects=resources.projects,
                                    project_id=project.project_id,
                                ),
                            ),
                            decomposer=decomposer,
                            owner=f"worker-{os.getpid()}-{i}",
                            engine_adapters=adapters,
                            allow_list=allow_list,
                            azure_client=cloud_client,
                            deploy=deploy,
                            sabbath=sabbath,
                            eternity=eternity,
                        )
                        for i in range(count)
                    ]

                runs: list[Callable[[], Awaitable[bool]]]
                wake: UUID | None
                if all_projects:
                    count = (
                        1
                        if eternity is not None
                        else Main._lanes(parallelism, engines=None, declared=None)
                    )

                    async def serve(project_id: UUID) -> list[WorkerLoop] | None:
                        served = await resources.projects.get(project_id)
                        if served is None:
                            return None
                        typer.echo(f"serving project={served.name} ({served.project_id})")
                        try:
                            return await loops_for(served, count)
                        except (typer.Exit, ValueError, ConfigError) as exc:
                            # typer.Exit's reason was said as it was raised; a malformed
                            # project config (a forbidden `engine_environment`) is said here.
                            reason = "" if isinstance(exc, typer.Exit) else f" ({exc})"
                            typer.echo(
                                f"project {served.name} refused{reason}: its jobs stay queued "
                                "for a worker that can serve them",
                                err=True,
                            )
                            return None

                    everyone = MultiProjectWorker(
                        jobs=resources.jobs, loops_for=serve, sabbath=sabbath
                    )
                    runs = [functools.partial(everyone.run_once, i) for i in range(count)]
                    wake = None
                    # The reaper's pass reads every project; the id only labels its report,
                    # so it runs once this worker has served a project to label it with.

                    def reap_target() -> UUID | None:
                        return everyone.last_served

                    # Every project this worker serves has its gates swept, not only the
                    # last one it happened to serve.
                    remind_scope: UUID | None = None
                    target = "all projects"
                    # Each project has its own target, so none is named for the worker.
                    deploy_note = ""
                else:

                    async def _resolve_project() -> ProjectRecord | None:
                        if project_opt is not None:
                            return await resources.projects.get(project_opt)
                        # The newest project with work left: serving an abandoned or
                        # finished one only spends preflights on it.
                        ended = (Phase.DONE, Phase.ABANDONED)
                        every = await resources.projects.list_all()
                        return next((p for p in every if p.phase not in ended), None)

                    project = await _resolve_project()
                    # A one-shot CLI run should fail fast when there is nothing to
                    # work on. A long-lived deployment must not: exiting there is a
                    # restart loop that ends only when a human creates a project,
                    # and the crash counter makes a perfectly healthy worker look
                    # broken. Waiting is opt-in so the CLI default stays honest.
                    while project is None and wait_for_project is not None:
                        typer.echo(f"no project yet; polling every {wait_for_project:g}s")
                        await CliComposition.current().sleep(wait_for_project)
                        project = await _resolve_project()
                    if project is None:
                        typer.echo("no projects found; create one with `vibey new` first")
                        raise typer.Exit(1)
                    typer.echo(f"serving project {project.name} ({project.project_id})")
                    loops = await loops_for(project, None)
                    deploy_note = f"deploy_target={Main._declared_deploy(project).target} "
                    runs = [
                        functools.partial(loop_.run_once, project.project_id) for loop_ in loops
                    ]
                    wake = project.project_id
                    served_id = project.project_id

                    def reap_target() -> UUID | None:
                        return served_id

                    remind_scope = served_id
                    count = len(loops)
                    target = f"project={project.name}"

                resources.queue_consumer.set_prefetch(count)
                notifier = await resources.wakeup.open()

                typer.echo(
                    f"worker started: {target} "
                    f"engines={engines_opt or 'all'} parallelism={count} provider={provider} "
                    f"{deploy_note}cloud={cloud_mode}"
                )
                # A worker killed outright could not remove its containers and networks: remove
                # those whose owner process is gone (a live worker's are never touched).
                await EngineContainerLauncher.reap_all_orphans()

                # TEMPORARY: pinning down why a scaled-in pod isn't draining within
                # the expected ~60s on minikube (observed: stuck well past 5m, the
                # SIGTERM handler registered above never firing its own echo).
                # Cheap enough to leave on: one line per loop per iteration,
                # nothing per-job.
                async def drive(run: Callable[[], Awaitable[bool]], *, idx: int) -> None:
                    iteration = 0
                    while not draining.is_set():
                        iteration += 1
                        typer.echo(f"drive[{idx}] iter={iteration} calling run_once", err=True)
                        worked = await run()
                        typer.echo(
                            f"drive[{idx}] iter={iteration} run_once returned worked={worked}",
                            err=True,
                        )
                        if worked:
                            typer.echo("processed one job")
                            if once:
                                return
                            continue
                        if once:
                            typer.echo("no ready job")
                            return
                        # A reap that fails is reported and the loop goes on: the worker's
                        # own work never dies of its housekeeping (#1108 review finding 8).
                        try:
                            await resources.jobs.reap()
                        except Exception as exc:
                            typer.echo(f"drive[{idx}] lease reap failed: {exc}", err=True)
                        # Stale ready work and the broker, at most once per interval across
                        # every drive loop (ADR-0056); the lease reap just ran above.
                        labelled = reap_target()
                        if labelled is not None:
                            try:
                                await resources.queue_reaper.run_if_due(labelled)
                            except Exception as exc:
                                typer.echo(f"drive[{idx}] queue reap failed: {exc}", err=True)
                        # Gates still waiting get their reminders, and a gate nobody was
                        # told about is said once -- at most once per interval across every
                        # drive loop, like the reap above. Unlike the reap's label, this scope
                        # filters: an all-projects worker sweeps every project's gates.
                        try:
                            await resources.gate_reminder.run_if_due(remind_scope)
                        except Exception as exc:
                            typer.echo(f"drive[{idx}] gate reminders failed: {exc}", err=True)
                        # A gate whose kind its project declared under `[human_gates]
                        # timeout_defaults` resolves to its default once it has waited; every
                        # other gate waits for a person (12.d: silence is not consent).
                        try:
                            await resources.gate_timeouts.run_if_due(remind_scope)
                        except Exception as exc:
                            typer.echo(f"drive[{idx}] gate timeouts failed: {exc}", err=True)
                        # A project that declared `[ledger] standard_n` has its next old
                        # window queued to be sealed (vibey#114). Nothing is removed.
                        try:
                            await resources.ledger_rotation.run_if_due(remind_scope)
                        except Exception as exc:
                            typer.echo(f"drive[{idx}] ledger rotation failed: {exc}", err=True)
                        # Only when the operator said `--auto-answer`: the retry and interview
                        # gates this project's worker may answer, up to its limit.
                        if auto_answers is not None:
                            try:
                                report = await auto_answers.run(remind_scope)
                            except Exception as exc:
                                typer.echo(
                                    f"drive[{idx}] gate auto-answers failed: {exc}", err=True
                                )
                            else:
                                for line in GateAutoAnswer.auto_answer_lines(
                                    report, limit=auto_answer_limit
                                ):
                                    typer.echo(line, err=True)
                        # Only when the operator said `--auto-accept-design`: accept this
                        # project's DESIGN spec once DESIGN has settled, and say what it waits for.
                        if design_accept is not None:
                            try:
                                accept_report = await design_accept.run(remind_scope)
                            except Exception as exc:
                                typer.echo(
                                    f"drive[{idx}] design auto-accept failed: {exc}", err=True
                                )
                            else:
                                for line in DesignAutoAcceptSupport.auto_accept_design_lines(
                                    accept_report
                                ):
                                    typer.echo(line, err=True)
                        typer.echo(
                            f"drive[{idx}] iter={iteration} reap done, waiting for notify", err=True
                        )
                        await notifier.wait_for_job_ready(wake, timeout=timedelta(seconds=5))
                    typer.echo(f"drive[{idx}] draining flag observed, exiting loop", err=True)

                # 8.g: one loop samples every source on the [measure] period, beside the jobs.
                measure_stop = asyncio.Event()
                ticker_task: asyncio.Task[None] | None = None
                if resources.measurements is not None:
                    residency = OllamaResidencySampler(
                        os.environ.get(OllamaChat.OLLAMA_URL_ENV) or OllamaChat.DEFAULT_OLLAMA_URL,
                        clock=resources.clock,
                        instance=platform.node(),
                        enabled=local_engines_on.is_set,
                    )
                    ticker = MeasurementTicker(
                        (*resources.measurement_sources, residency),
                        resources.measurements,
                        clock=resources.clock,
                        interval_seconds=float(resources.measure.sample_seconds),
                        logger=StructlogAppLogger(component="measure-ticker"),
                        instance=platform.node(),
                    )
                    ticker_task = asyncio.create_task(ticker.run(measure_stop))

                try:
                    if once or count == 1:
                        await drive(runs[0], idx=0)
                    else:
                        # A bare gather leaves the siblings running when one loop raises:
                        # the worker would then close the notifier and the pool under
                        # loops still claiming work, and asyncio.run's shutdown would be
                        # left to cancel them with the pool already closing (#1255). The
                        # siblings are stopped here, while everything they use is open.
                        drivers = [
                            asyncio.create_task(drive(run, idx=i)) for i, run in enumerate(runs)
                        ]
                        try:
                            await asyncio.gather(*drivers)
                        finally:
                            for driver in drivers:
                                driver.cancel()
                            await asyncio.gather(*drivers, return_exceptions=True)
                finally:
                    # A session leads its own process group, so it would outlive a worker
                    # stopped by Ctrl-C; end every one still running before going.
                    await LoopProcessAdapter.end_active_sessions()
                    # ...and the containers they ran in, and the egress gate, which outlive it.
                    await EngineContainerLauncher.close_all()
                    await VmEngineLauncher.close_all()
                    measure_stop.set()
                    if ticker_task is not None:
                        await ticker_task
                    await resources.queue_consumer.drain()
                    await resources.wakeup.close(notifier)

        with Errors.guard():
            asyncio.run(run_worker())

    HelpLayout().apply(app)

    CommandExamples().apply(app)

    @staticmethod
    def run(argv: Sequence[str] | None = None) -> None:
        """The `vibey` command. `-w`/`--workflows` among the leading global options sends the
        command line to GitHub's runners (ADR-0085); anything else is this app, as it always was.

        Module-level as a console entry point must be: `[project.scripts]` names a callable."""
        tokens = list(sys.argv[1:] if argv is None else argv)
        remote, forwarded = RemoteCommand.workflows_invocation().split(tokens)
        if remote:
            raise SystemExit(WorkflowsCommand.workflows().run(forwarded))
        Main.app(args=tokens, prog_name="vibey")

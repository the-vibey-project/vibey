# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Main` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MainInterface(Protocol):
    @staticmethod
    def main(
        ctx: Any,
        version: bool = ...,
        verbose: int = ...,
        quiet: bool = ...,
        log_level: str | None = ...,
        log_file: Path | None = ...,
        workflows: bool = ...,
    ) -> None:
        """vibey: your AI principal software engineer, from specification to reviewed code."""
        ...

    @staticmethod
    def new_project(
        name: str,
        repo: Path = ...,
        intake: str | None = ...,
        max_cycles: int = ...,
        max_cycle_dollars: float | None = ...,
        max_cycle_turns: int | None = ...,
        skills_context_mode: str = ...,
        skills_context_budget: int = ...,
        design_default_scope: str | None = ...,
        no_deploy: bool = ...,
        review: bool = ...,
        deploy: bool = ...,
        accept_spec_json: Path | None = ...,
        build: bool = ...,
        plan: Path | None = ...,
        check: list[str] | None = ...,
        intake_file: Path | None = ...,
        source_url: str | None = ...,
        source_kind: str | None = ...,
        offer: str | None = ...,
        ignore_sabbath: Any = ...,
        as_json: bool = ...,
    ) -> None:
        """Create a project and enqueue its first DESIGN interview (or, with a spec, skip DESIGN)."""
        ...

    @staticmethod
    def explain(code: str | None = ..., list_all: bool = ...) -> None:
        """Explain an error code: what caused it and what to do about it. Needs no database."""
        ...

    @staticmethod
    def sabbath_status() -> None:
        """The Sabbath window on this host (sub-doctrine 8.i): zone, location source, and when the current or next rest ends. Reads only; never held."""
        ...

    @staticmethod
    def eternity_status() -> None:
        """ETERNITY on this host: one lane at a time, a duty cycle, and what the host reads now (#1178). Reads only; never held."""
        ...

    @staticmethod
    def list_projects(as_json: bool = ...) -> None:
        """List every project, newest first: its id, phase, cycle, and open gates."""
        ...

    @staticmethod
    def list_gates(
        project_id: UUID | None = ..., as_json: bool = ..., remind: bool = ..., dry_run: bool = ...
    ) -> None:
        """List open gates, oldest first, each with the `vibey answer` command that answers it."""
        ...

    @staticmethod
    def design(ctx: Any) -> None:
        """Enqueue or resume the project's DESIGN interview, or manage it via subcommands."""
        ...

    @staticmethod
    def resume_design(project_id: UUID, priority: bool = ...) -> None:
        """Enqueue or resume the project's DESIGN interview."""
        ...

    @staticmethod
    def answer(
        gate_id: UUID,
        answers: list[str] | None = ...,
        choice: str | None = ...,
        verdict: str | None = ...,
        notes: str | None = ...,
        raw: str | None = ...,
        defaults: bool = ...,
        by: str | None = ...,
        request_id: str | None = ...,
    ) -> None:
        """Answer a parked gate: QUESTION_ID=ANSWER pairs, --choice, --verdict, or --raw."""
        ...

    @staticmethod
    def work_once(
        project_id: UUID,
        provider: str | None = ...,
        max_turns: int = ...,
        max_dollars: float = ...,
        ollama_model: str | None = ...,
        ignore_sabbath: Any = ...,
    ) -> None:
        """Process one ready DESIGN job; live ClaudeLoop use is explicit and capped."""
        ...

    @staticmethod
    def skip_design(
        project_id: UUID,
        check: list[str] | None = ...,
        plan: Path | None = ...,
        dry_run: bool = ...,
        by: str | None = ...,
        ignore_sabbath: Any = ...,
    ) -> None:
        """Start BUILD from the intake and the answers so far, without finishing DESIGN."""
        ...

    @staticmethod
    def accept_design(project_id: UUID, spec_json: Path | None = ..., visual: bool = ...) -> None:
        """Accept the synthesized spec, optionally importing JSON first."""
        ...

    @staticmethod
    def visual(ctx: Any) -> None:
        """Settle the VISUAL_DESIGN interstitial via subcommands."""
        ...

    @staticmethod
    def accept_visual(project_id: UUID) -> None:
        """Accept the reviewed visual plan and enter BUILD."""
        ...

    @staticmethod
    def waive_visual(project_id: UUID) -> None:
        """Explicitly waive the visual plan (inventory must still be complete) and enter BUILD."""
        ...

    @staticmethod
    def watch_dashboard(
        project_id: UUID | None = ..., replay: bool = ..., speed: float = ...
    ) -> None:
        """Live dashboard monitoring current phase, queue, circuits, worktrees, and ledger tail."""
        ...

    @staticmethod
    def recover(
        project_id: UUID | None = ...,
        all_projects: bool = ...,
        stop_workers_first: bool = ...,
        include_shared: bool = ...,
        grace: float = ...,
        dry_run: bool = ...,
    ) -> None:
        """Recover stuck leased jobs, setting them back to ready state."""
        ...

    @staticmethod
    def up(
        ctx: Any,
        timeout: float = ...,
        install_postgres: bool = ...,
        hub: bool = ...,
        worker: bool = ...,
        loops: bool = ...,
        log: Path | None = ...,
        dry_run: bool = ...,
    ) -> None:
        """Bring vibey up: check the database, start the hub and one worker for every project."""
        ...

    @staticmethod
    def retry(
        ctx: Any,
        project_id: UUID,
        max_attempts: int = ...,
        keep_workers: bool = ...,
        start_worker: bool = ...,
        log: Path | None = ...,
        grace: float = ...,
        dry_run: bool = ...,
    ) -> None:
        """Get a stalled project moving again: stop old workers, grant attempts, start a worker."""
        ...

    @staticmethod
    def status(project_id: UUID | None = ..., as_json: bool = ...) -> None:
        """Show status of the project, queue, and engine circuits."""
        ...

    @staticmethod
    def engines(project_id: UUID | None = ..., as_json: bool = ..., traceback: Any = ...) -> None:
        """Show engine health, circuit breakers, and selection metrics."""
        ...

    @staticmethod
    def loops(ctx: Any, as_json: bool = ...) -> None:
        """List the two loops, their engines at every effort, and what each engine can do."""
        ...

    @staticmethod
    def models(as_json: bool = ..., default_tag: bool = ...) -> None:
        """List the local model families and what the Ollama here says each model can do."""
        ...

    @staticmethod
    def cost(project_id: UUID | None = ..., as_json: bool = ..., traceback: Any = ...) -> None:
        """Show the cycle's spend against the caps the budget brake enforces."""
        ...

    @staticmethod
    def ledger(ctx: Any) -> None:
        """Inspect the append-only event ledger."""
        ...

    @staticmethod
    def ledger_show(
        project_id: UUID | None = ...,
        limit: int = ...,
        phase: str | None = ...,
        kind: str | None = ...,
        as_json: bool = ...,
    ) -> None:
        """Show the append-only event ledger history."""
        ...

    @staticmethod
    def deploy(ctx: Any) -> None:
        """Manage and inspect Phase ④, ⑤, ⑥ deployments."""
        ...

    @staticmethod
    def deploy_start(project_id: UUID, by: str | None = ...) -> None: ...

    @staticmethod
    def deploy_status(project_id: UUID | None = ...) -> None:
        """Show deployment status, active phase, live endpoints, and verification state."""
        ...

    @staticmethod
    def deploy_inspect(project_id: UUID | None = ...) -> None:
        """Inspect the active DeploymentSpec, scope digest, and topology configuration."""
        ...

    @staticmethod
    def deploy_plan(project_id: UUID | None = ...) -> None:
        """Queue a plan evaluation for the deployment spec, and show the newest one a worker has recorded."""
        ...

    @staticmethod
    def deploy_cancel(project_id: UUID | None = ...) -> None:
        """Queue the cancellation of this project's deployment (ADR-0013: any deployment phase may be abandoned)."""
        ...

    @staticmethod
    def deploy_rollback(project_id: UUID | None = ...) -> None:
        """Queue a rollback to the last earlier verified deployment state (DEPLOY_REVIEW only)."""
        ...

    @staticmethod
    def install(
        postgres: bool = ...,
        database: bool = ...,
        model: bool = ...,
        db_name: str = ...,
        owner_role: str = ...,
        app_role: str = ...,
        admin_user: str | None = ...,
        wait_seconds: float = ...,
        only: list[str] | None = ...,
        with_: list[str] | None = ...,
        ollama: bool = ...,
        rabbitmq: bool = ...,
        yes: bool = ...,
        no_model: bool = ...,
        model_name: str | None = ...,
        check: bool = ...,
    ) -> None:
        """Install what vibey needs on this machine."""
        ...

    @staticmethod
    def doctor(
        conformance: bool = ...,
        engine: str | None = ...,
        record: bool = ...,
        record_project: UUID | None = ...,
        cluster: bool = ...,
        worker_engines: str | None = ...,
        worker_provider: str | None = ...,
        install_postgres: bool = ...,
        sovereign_fit: bool = ...,
        fit_output: Path | None = ...,
        as_json: bool = ...,
    ) -> None:
        """Check local PostgreSQL, engine health, auth status, and conformance."""
        ...

    @staticmethod
    def migrate() -> None:
        """Apply migrations as the owner and reconcile the application role's grants."""
        ...

    @staticmethod
    def operator(namespace: str | None = ...) -> None:
        """Run the Kubernetes operator: reconcile VibeyProject custom resources."""
        ...

    @staticmethod
    def worker(
        engines_opt: str | None = ...,
        parallelism: int = ...,
        once: bool = ...,
        provider_opt: str | None = ...,
        max_turns: int = ...,
        max_dollars: float = ...,
        ollama_model: str | None = ...,
        project_opt: UUID | None = ...,
        wait_for_project: float | None = ...,
        cloud: str | None = ...,
        azure: str | None = ...,
        all_projects: bool = ...,
        ignore_sabbath: Any = ...,
        eternity_mode: Any = ...,
        auto_answer: bool = ...,
        auto_answer_limit: int = ...,
        local_max_turns: str | None = ...,
        auto_record_research_gaps: bool = ...,
        autonomous: bool = ...,
        auto_accept_design: bool = ...,
        auto_accept_review: bool = ...,
        auto_finish_local: bool = ...,
        auto_publish: bool = ...,
        auto_accept_all: bool = ...,
        accept_spec_json: Path | None = ...,
    ) -> None:
        """Long-running worker: LISTEN vibey_job_ready, dispatch across all phases."""
        ...

    @staticmethod
    def run(argv: Sequence[str] | None = ...) -> None:
        """The `vibey` command. `-w`/`--workflows` among the leading global options sends the command line to GitHub's runners (ADR-0085); anything else is this app, as it always was."""
        ...

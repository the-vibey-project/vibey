# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from uuid import UUID

import kopf

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.answer_plan import AnswerPlan
from vibey.application.engine.models.surface_component import SurfaceComponent
from vibey.application.engine.services.operator_projection import OperatorProjection
from vibey.application.engine.services.project_kickoff import ProjectKickoff
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.loop_profile_declaration import LoopProfileDeclaration
from vibey.infrastructure.engine.contracts.operator_composition import OperatorComposition
from vibey.infrastructure.engine.controllers.interfaces.handlers_interface import HandlersInterface
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.apps_api_interface import AppsApiInterface
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner


class Handlers(HandlersInterface):
    """kopf handlers for the VibeyProject custom resource.

    Deliberately thin. Every decision worth testing lives in
    `application/operator_projection.py`, which is pure, and every write goes
    through the same application services the CLI uses -- runbook 05 names the
    alternative as a real risk: a custom resource growing its own copy of the
    transition, enqueue, and answer logic, which then drifts from `vibey new`
    and `vibey answer` without anyone noticing.

    The CR is declarative and level-triggered, so every handler here must be
    safe to run again on unchanged input. Creating a project is guarded by the
    id recorded in `status`; enqueueing the interview is guarded by the job's
    idempotency key; answering is guarded by the gate no longer being open.
    """

    GROUP = "vibey.dev"

    VERSION = "v1alpha1"

    PLURAL = "vibeyprojects"

    SURFACE_PLURAL = "vibeysurfaces"

    RECONCILE_INTERVAL = 15.0

    SURFACE_RECONCILE_INTERVAL = 60.0

    ANSWERED_BY = "operator"

    DEFAULT_COMPOSITION = OperatorComposition(open_app=BootstrapSupport.build_app)

    @staticmethod
    def _composition(memo: kopf.Memo | None) -> OperatorComposition[AppResources]:
        """What `run` seeded into kopf's memo, else the production composition."""
        composition: OperatorComposition[AppResources] | None = getattr(memo, "composition", None)
        return composition or Handlers.DEFAULT_COMPOSITION

    @staticmethod
    def _project_config(name: str, spec: Mapping[str, Any]) -> dict[str, object]:
        config: dict[str, object] = {
            "project": {"name": name, "repo": str(spec.get("repo", "."))},
        }
        if spec.get("maxCycleDollars") is not None:
            config["max_cycle_dollars"] = spec["maxCycleDollars"]
        if spec.get("maxCycleTurns") is not None:
            config["max_cycle_turns"] = spec["maxCycleTurns"]
        if spec.get("engines"):
            config["engines"] = list(spec["engines"])
        if spec.get("skillsContext") is not None:
            context = spec["skillsContext"]
            if not isinstance(context, Mapping):
                raise ValueError("spec.skillsContext must be an object")
            config["skills_context"] = dict(context)
        # What a gate command and an engine session may see of the worker's environment:
        # the same objects `vibey new` reads from vibey.toml's [gates] and
        # [engine_environment], validated by the parsers the worker builds them with. The
        # third, [loop_profile], is what lets service mode honour them (ADR-0139).
        for field, key in (
            ("gates", "gates"),
            ("engineEnvironment", "engine_environment"),
            ("loopProfile", "loop_profile"),
        ):
            if spec.get(field) is not None:
                declared = spec[field]
                if not isinstance(declared, Mapping):
                    raise ValueError(f"spec.{field} must be an object")
                config[key] = dict(declared)
        SubprocessGateRunner.from_config(config)
        EngineEnvironmentPolicy.from_config(config)
        LoopProfileDeclaration().name_from(config)
        return config

    @staticmethod
    async def ensure_project(
        resources: AppResources,
        *,
        name: str,
        spec: Mapping[str, Any],
        known_project_id: str | None,
    ) -> ProjectRecord:
        """Return the project this CR refers to, creating it only once.

        `status.projectId` is the guard. Without it a re-created CR, or a
        reconcile that fired before the first status patch landed, would start a
        second project against the same repository.
        """
        if known_project_id is not None:
            existing = await resources.projects.get(UUID(known_project_id))
            if existing is not None:
                return existing

        project = await resources.projects.create(
            name,
            Path(str(spec.get("repo", "."))),
            max_cycles=int(spec.get("maxCycles", 10)),
            config=Handlers._project_config(name, spec),
        )
        await ProjectKickoff.enqueue_design_interview(
            projects=resources.projects,
            jobs=resources.jobs,
            project_id=project.project_id,
            origin="operator",
        )
        return project

    @staticmethod
    async def apply_answers(
        resources: AppResources,
        *,
        project_id: UUID,
        spec_answers: Mapping[str, object],
    ) -> AnswerPlan:
        """Apply `spec.answers` through the same service `vibey answer` uses.

        Each answer's request id is derived from the gate and the answer, so every reconcile
        of an unchanged spec is the same request: a replay that already landed is a no-op.
        A gate someone else answered between the listing and the answer is refused by the
        compare-and-set, and reported with the other ignored answers rather than dropped.
        """
        open_gates = await resources.gates.open_for_project(project_id)
        plan = OperatorProjection.plan_answers(spec_answers, open_gates)
        applied: list[tuple[UUID, Mapping[str, object]]] = []
        refused: list[tuple[str, str]] = []
        for gate_id, payload in plan.apply:
            request_id = resources.gate_answers.derived_request_id(
                Handlers.ANSWERED_BY, gate_id, payload
            )
            try:
                await resources.gate_answers.answer(
                    gate_id, payload, by=Handlers.ANSWERED_BY, request_id=request_id
                )
            except GateAlreadyAnswered as exc:
                refused.append((str(gate_id), f"answered elsewhere first, by {exc.answered_by}"))
                continue
            except VibeyError as exc:
                # One gate that cannot be answered never stops the rest of the spec, and the
                # reason is reported rather than dropped.
                refused.append((str(gate_id), f"not answered: {exc}"))
                continue
            applied.append((gate_id, payload))
        return AnswerPlan(apply=tuple(applied), ignored=plan.ignored + tuple(refused))

    @staticmethod
    async def build_status(resources: AppResources, *, project_id: UUID) -> dict[str, object]:
        project = await resources.projects.get(project_id)
        if project is None:
            return {
                "projectId": str(project_id),
                "phase": "unknown",
                "conditions": [
                    {
                        "type": "Ready",
                        "status": "Unknown",
                        "reason": "ProjectMissing",
                        "message": "status names a project that no longer exists",
                    }
                ],
            }
        open_gates = await resources.gates.open_for_project(project_id)
        return OperatorProjection.project_status(project, open_gates)

    @staticmethod
    @kopf.on.create(GROUP, VERSION, PLURAL)
    async def on_create(  # type: ignore[override]  # kopf's decorator re-types the handler
        spec: Mapping[str, Any],
        name: str | None,
        patch: kopf.Patch,
        memo: kopf.Memo | None = None,
        **_: Any,
    ) -> None:
        async with Handlers._composition(memo).open_app() as resources:
            project = await Handlers.ensure_project(
                resources,
                name=str(name),
                spec=spec,
                known_project_id=None,
            )
            patch.status.update(
                await Handlers.build_status(resources, project_id=project.project_id)
            )

    @staticmethod
    @kopf.timer(GROUP, VERSION, PLURAL, interval=RECONCILE_INTERVAL)
    async def reconcile(  # type: ignore[override]  # kopf's decorator re-types the handler
        spec: Mapping[str, Any],
        status: Mapping[str, Any],
        name: str | None,
        patch: kopf.Patch,
        memo: kopf.Memo | None = None,
        **_: Any,
    ) -> None:
        """Level-triggered: recompute from observed state every interval rather
        than reacting to events, so a missed event or a restarted operator
        changes nothing about the outcome."""
        async with Handlers._composition(memo).open_app() as resources:
            project = await Handlers.ensure_project(
                resources,
                name=str(name),
                spec=spec,
                known_project_id=status.get("projectId"),
            )
            answers = spec.get("answers") or {}
            plan = await Handlers.apply_answers(
                resources,
                project_id=project.project_id,
                spec_answers=answers,
            )
            new_status = await Handlers.build_status(resources, project_id=project.project_id)
            if plan.ignored:
                new_status["ignoredAnswers"] = [
                    {"key": key, "reason": reason} for key, reason in plan.ignored
                ]
            patch.status.update(new_status)

    @staticmethod
    def run(*, namespace: str | None = None, runner: Callable[..., None] | None = None) -> None:
        """Block running the kopf event loop. Separated so the handlers above
        stay importable and testable without starting an operator.

        The memo seeds every resource's `memo` with the composition the handlers read.
        """
        (runner or kopf.run)(
            namespace=namespace,
            clusterwide=namespace is None,
            memo=kopf.Memo(composition=Handlers.DEFAULT_COMPOSITION),
        )

    @staticmethod
    def _surface_deployments(spec: Mapping[str, Any]) -> list[str]:
        entries = spec.get("components", [])
        if not isinstance(entries, list):
            raise ValueError("spec.components must be a list")
        names: list[str] = []
        for entry in entries:
            if not isinstance(entry, Mapping) or not isinstance(entry.get("deployment"), str):
                raise ValueError("every spec.components entry must name a deployment")
            names.append(entry["deployment"])
        return names

    @staticmethod
    async def deployment_health(
        namespace: str,
        deployment: str,
        *,
        client_factory: Callable[[], AppsApiInterface] = DEFAULT_COMPOSITION.apps_client,
    ) -> SurfaceComponent:
        """Observed (available, desired) replicas for one Deployment.

        Any read failure is a zero, not an exception: from the surface's point
        of view a Deployment the API will not describe has nothing serving.
        """
        import asyncio

        try:
            api = client_factory()
            reply = await asyncio.to_thread(
                api.read_namespaced_deployment_status, deployment, namespace
            )
            available = reply.status.available_replicas or 0
            return SurfaceComponent(
                deployment=deployment, available=available, desired=reply.spec.replicas
            )
        except Exception:  # noqa: BLE001  # nosec B110 - unreadable means not serving
            return SurfaceComponent(deployment=deployment, available=0, desired=None)

    @staticmethod
    async def reconcile_surface(
        *,
        name: str,
        namespace: str,
        spec: Mapping[str, Any],
        client_factory: Callable[[], AppsApiInterface] = DEFAULT_COMPOSITION.apps_client,
    ) -> dict[str, object]:
        """The status patch for one VibeySurface CR, factored for tests."""
        components = [
            await Handlers.deployment_health(namespace, deployment, client_factory=client_factory)
            for deployment in Handlers._surface_deployments(spec)
        ]
        return OperatorProjection.surface_status(name, components)

    @staticmethod
    @kopf.on.create(GROUP, VERSION, SURFACE_PLURAL)
    async def on_surface_create(  # type: ignore[override]  # kopf's decorator re-types the handler
        spec: Mapping[str, Any],
        name: str | None,
        namespace: str | None,
        patch: kopf.Patch,
        memo: kopf.Memo | None = None,
        **_: Any,
    ) -> None:
        patch.status.update(
            await Handlers.reconcile_surface(
                name=str(name),
                namespace=str(namespace),
                spec=spec,
                client_factory=Handlers._composition(memo).apps_client,
            )
        )

    @staticmethod
    @kopf.timer(GROUP, VERSION, SURFACE_PLURAL, interval=SURFACE_RECONCILE_INTERVAL)
    async def reconcile_surface_cron(  # type: ignore[override]  # kopf's decorator re-types the handler
        spec: Mapping[str, Any],
        name: str | None,
        namespace: str | None,
        patch: kopf.Patch,
        memo: kopf.Memo | None = None,
        **_: Any,
    ) -> None:
        """Level-triggered like the project reconcile: recompute from observed
        Deployment state every interval, so a missed event changes nothing."""
        patch.status.update(
            await Handlers.reconcile_surface(
                name=str(name),
                namespace=str(namespace),
                spec=spec,
                client_factory=Handlers._composition(memo).apps_client,
            )
        )

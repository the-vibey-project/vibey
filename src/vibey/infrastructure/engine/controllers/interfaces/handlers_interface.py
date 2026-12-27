# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Handlers` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.application.engine.models.answer_plan import AnswerPlan
    from vibey.application.engine.models.surface_component import SurfaceComponent
    from vibey.bootstrap.engine.models.app_resources import AppResources


@runtime_checkable
class HandlersInterface(Protocol):
    @staticmethod
    async def ensure_project(
        resources: AppResources, *, name: str, spec: Mapping[str, Any], known_project_id: str | None
    ) -> ProjectRecord:
        """Return the project this CR refers to, creating it only once."""
        ...

    @staticmethod
    async def apply_answers(
        resources: AppResources, *, project_id: UUID, spec_answers: Mapping[str, object]
    ) -> AnswerPlan:
        """Apply `spec.answers` through the same service `vibey answer` uses."""
        ...

    @staticmethod
    async def build_status(resources: AppResources, *, project_id: UUID) -> dict[str, object]: ...

    @staticmethod
    async def on_create(
        spec: Mapping[str, Any], name: str | None, patch: Any, memo: Any = ..., **_: Any
    ) -> None: ...

    @staticmethod
    async def reconcile(
        spec: Mapping[str, Any],
        status: Mapping[str, Any],
        name: str | None,
        patch: Any,
        memo: Any = ...,
        **_: Any,
    ) -> None:
        """Level-triggered: recompute from observed state every interval rather than reacting to events, so a missed event or a restarted operator changes nothing about the outcome."""
        ...

    @staticmethod
    def run(*, namespace: str | None = ..., runner: Callable[..., None] | None = ...) -> None:
        """Block running the kopf event loop. Separated so the handlers above stay importable and testable without starting an operator."""
        ...

    @staticmethod
    async def deployment_health(
        namespace: str, deployment: str, *, client_factory: Callable[[], Any] = ...
    ) -> SurfaceComponent:
        """Observed (available, desired) replicas for one Deployment."""
        ...

    @staticmethod
    async def reconcile_surface(
        *,
        name: str,
        namespace: str,
        spec: Mapping[str, Any],
        client_factory: Callable[[], Any] = ...,
    ) -> dict[str, object]:
        """The status patch for one VibeySurface CR, factored for tests."""
        ...

    @staticmethod
    async def on_surface_create(
        spec: Mapping[str, Any],
        name: str | None,
        namespace: str | None,
        patch: Any,
        memo: Any = ...,
        **_: Any,
    ) -> None: ...

    @staticmethod
    async def reconcile_surface_cron(
        spec: Mapping[str, Any],
        name: str | None,
        namespace: str | None,
        patch: Any,
        memo: Any = ...,
        **_: Any,
    ) -> None:
        """Level-triggered like the project reconcile: recompute from observed Deployment state every interval, so a missed event changes nothing."""
        ...

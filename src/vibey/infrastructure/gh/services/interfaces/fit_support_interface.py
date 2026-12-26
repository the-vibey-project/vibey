# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FitSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.infrastructure.gh.models.fit import Fit
    from vibey.infrastructure.gh.models.machine import Machine
    from vibey.infrastructure.gh.models.model import Model
    from vibey.infrastructure.gh.models.observation import Observation
    from vibey.infrastructure.gh.services.interfaces.estimate_interface import EstimateInterface
    from vibey.infrastructure.gh.services.interfaces.graded_estimator_interface import (
        GradedEstimatorInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
        MemorySamplerInterface,
    )


@runtime_checkable
class FitSupportInterface(Protocol):
    @staticmethod
    def machine_sampler(
        platform_name: str = ..., *, run: Callable[..., str] | None = ...
    ) -> MemorySamplerInterface:
        """The sampler that can actually read this machine."""
        ...

    @staticmethod
    def sample_machine(
        platform_name: str = ..., *, run: Callable[..., str] | None = ...
    ) -> Machine:
        """Read the hardware side on whichever machine this actually is."""
        ...

    @staticmethod
    def sample_model(
        name: str,
        base_url: str | None = ...,
        *,
        run: Callable[..., str] | None = ...,
        which: Callable[[str], str | None] | None = ...,
    ) -> Model | None:
        """Read the model side from the runner itself. None when the runner does not hold the model or cannot be read — the caller must not proceed on an assumed model (doctrine 10)."""
        ...

    @staticmethod
    def estimate_from(
        observations: list[Observation],
        floor_slots: float = ...,
        *,
        estimator: GradedEstimatorInterface | None = ...,
    ) -> EstimateInterface:
        """Fit s and τ to what actually ran."""
        ...

    @staticmethod
    def saturating_wait(service_s: float, queue_depth: int, slots: float) -> float:
        """Projected wait, superlinear in queue depth."""
        ...

    @staticmethod
    def headroom_gb(machine: Machine, model: Model, slots: float) -> float:
        """Paging headroom the projection wants: one resident model plus a per-slot context share, less what is already available. Zero means the fit is comfortable and nothing needs to grow."""
        ...

    @staticmethod
    def decide(
        machine: Machine,
        model: Model | None,
        est: Any,
        *,
        queue_depth: int,
        payload_bytes: int,
        deadline_s: float,
    ) -> Fit:
        """Admit, defer, or declare the floor — with the arithmetic in the reason."""
        ...

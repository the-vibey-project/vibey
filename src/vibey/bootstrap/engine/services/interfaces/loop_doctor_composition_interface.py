# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop doctor's composition. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.engine.services.interfaces.loop_doctor_interface import (
        LoopDoctorInterface,
    )


@runtime_checkable
class LoopDoctorCompositionInterface(Protocol):
    """Composes the loop doctor from the configuration and the environment."""

    def build(
        self, config: VibeyConfig | None, environ: Mapping[str, str], *, local_enabled: bool
    ) -> LoopDoctorInterface | None:
        """The doctor, or None when no AMQP URL is configured. Connects nowhere."""
        ...

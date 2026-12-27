# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DoctorCheck` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.services.interfaces.doctor_environment_interface import (
        DoctorEnvironmentInterface,
    )
    from vibey.domain.claudeloop.services.interfaces.backend_profile_interface import (
        BackendProfileInterface,
    )


@runtime_checkable
class DoctorCheckInterface(Protocol):
    @staticmethod
    def run_doctor(
        env: DoctorEnvironmentInterface,
        *,
        cwd: Path,
        backend: BackendProfileInterface | None = ...,
        auth_token: str | None = ...,
    ) -> Sequence[DoctorCheckInterface]:
        """``backend`` is the selected profile, or None for the default Anthropic backend. ``auth_token`` is its resolved token, or None when it could not be resolved (``auth_token_env`` names an unset variable)."""
        ...

    @staticmethod
    def all_passed(checks: Any) -> bool: ...

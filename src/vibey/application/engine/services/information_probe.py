# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether the inputs the project's current phase needs are at hand (#787, sub-doctrine 8.g)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final
from uuid import UUID

from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.information_probe_interface import (
    InformationProbeInterface,
)
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.domain.engine.models.phase import Phase


class InformationProbe(InformationProbeInterface):
    """Availability of information: the cycle's accepted specification and the declared secrets.

    A secret is "at hand" when the manager holds it; whether a service still honours it is
    agency, not this probe's. No secret value ever reaches a reading (SD-01 §1).
    """

    SPEC_PHASES: Final[frozenset[Phase]] = frozenset(
        {
            Phase.BUILD,
            Phase.REVIEW,
            Phase.DEPLOY_DESIGN,
            Phase.DEPLOY_EXECUTE,
            Phase.DEPLOY_REVIEW,
            Phase.DEPLOY,
        }
    )
    """The phases that consume an accepted specification."""

    def __init__(
        self,
        *,
        projects: ProjectStoreInterface,
        specs: DesignSpecRepositoryInterface,
        secrets: SecretsPortInterface,
        required_secrets: Sequence[str] = (),
        spec_phases: frozenset[Phase] = SPEC_PHASES,
    ) -> None:
        self._projects = projects
        self._specs = specs
        self._secrets = secrets
        self._required = tuple(required_secrets)
        self._spec_phases = spec_phases

    async def read(self, project_id: UUID) -> tuple[CoordinateReading, ...]:
        value, source = await self._availability(project_id)
        return (CoordinateReading("information", "availability", value, source),)

    async def _availability(self, project_id: UUID) -> tuple[float | None, str]:
        project = await self._projects.get(project_id)
        if project is None:
            return None, f"unmeasured — project {project_id} is not in the project store"
        if project.phase not in self._spec_phases:
            return None, (
                f"unmeasured — DESIGN writes the specification; project {project.name} is in "
                f"{project.phase.value}, so its inputs are measured from BUILD on"
            )
        if await self._specs.load(project_id, project.cycle) is None:
            return 0.0, (
                f"Run DESIGN for cycle {project.cycle}: no accepted specification is stored for it."
            )
        missing: list[str] = []
        unreadable: list[str] = []
        for key in self._required:
            try:
                await self._secrets.get_secret(key)
            except KeyError:
                missing.append(key)
            except (RuntimeError, OSError) as exc:
                unreadable.append(f"{key} ({exc})")
        if missing:
            return 0.0, f"Store the missing secret(s) in the secrets manager: {', '.join(missing)}."
        if unreadable:
            return None, (
                f"unmeasured — the secrets manager could not be read for: {'; '.join(unreadable)}"
            )
        declared = (
            f"{len(self._required)} required secret(s) present"
            if self._required
            else "no required secrets declared ([secrets] required)"
        )
        return 1.0, f"cycle {project.cycle}'s specification is stored; {declared}"
